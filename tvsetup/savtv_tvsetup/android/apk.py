"""Lecture d'un APK sans outil Android (zip + AndroidManifest.xml binaire)."""
from __future__ import annotations

import os

def _u16(b, o): return int.from_bytes(b[o:o + 2], "little")
def _u32(b, o): return int.from_bytes(b[o:o + 4], "little")


def _string_pool(b, off):
    count, flags, strings_start = _u32(b, off + 8), _u32(b, off + 16), _u32(b, off + 20)
    utf8 = bool(flags & 0x100)
    out = []
    for i in range(count):
        p = off + strings_start + _u32(b, off + 28 + 4 * i)
        if utf8:
            n = b[p]; p += 2 if n & 0x80 else 1          # longueur en caractères (ignorée)
            n = b[p]
            if n & 0x80:
                n = ((n & 0x7F) << 8) | b[p + 1]; p += 2
            else:
                p += 1
            out.append(b[p:p + n].decode("utf-8", "replace"))
        else:
            n = _u16(b, p); p += 2
            if n & 0x8000:
                n = ((n & 0x7FFF) << 16) | _u16(b, p); p += 2
            out.append(b[p:p + 2 * n].decode("utf-16-le", "replace"))
    return out


def parse_manifest(data: bytes) -> dict:
    """Lit le AndroidManifest.xml binaire : package, versionCode, versionName, minSdk, label."""
    if _u16(data, 0) != 0x0003:
        raise ValueError("manifeste binaire invalide")
    strings, res, off = [], {}, _u16(data, 2)
    info = {}
    while off + 8 <= len(data):
        typ, hsize, size = _u16(data, off), _u16(data, off + 2), _u32(data, off + 4)
        if size <= 0:
            break
        if typ == 0x0001:
            strings = _string_pool(data, off)
        elif typ == 0x0102:                                       # début d'élément
            ext = off + hsize
            name = strings[_u32(data, ext + 4)]
            a_start, a_size, a_count = _u16(data, ext + 8), _u16(data, ext + 10), _u16(data, ext + 12)
            attrs = {}
            for i in range(a_count):
                a = ext + a_start + i * a_size
                an = strings[_u32(data, a + 4)]
                raw, dtype, dval = _u32(data, a + 8), data[a + 15], _u32(data, a + 16)
                if raw != 0xFFFFFFFF:
                    attrs[an] = strings[raw]
                elif dtype == 0x03:
                    attrs[an] = strings[dval]
                elif dtype in (0x10, 0x11):
                    attrs[an] = dval
                elif dtype == 0x12:
                    attrs[an] = bool(dval)
                else:
                    attrs[an] = dval
            if name == "manifest":
                info.update(package=attrs.get("package"), versionCode=attrs.get("versionCode"),
                            versionName=attrs.get("versionName"))
            elif name == "uses-sdk":
                info.update(minSdk=attrs.get("minSdkVersion"), targetSdk=attrs.get("targetSdkVersion"))
        off += size
    return info


def apk_info(path) -> dict:
    """Infos d'un APK sans aapt (zip + manifeste binaire)."""
    import hashlib
    import zipfile
    with zipfile.ZipFile(path) as z:
        info = parse_manifest(z.read("AndroidManifest.xml"))
        info["abis"] = sorted({n.split("/")[1] for n in z.namelist() if n.startswith("lib/") and n.count("/") >= 2})
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    info["sha256"] = h.hexdigest()
    info["size"] = os.path.getsize(path)
    return info
