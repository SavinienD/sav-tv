// Sav TV : solveur de défis YouTube persistant (lecteur prétraité gardé en mémoire). Entrée/sortie : une ligne JSON par requête.
const S = {}; const dec = new TextDecoder(); const enc = new TextEncoder(); let buf = '';
function solve(m) {
  let s = S[m.k];
  if (!s) { if (!m.pp) return { type: 'need' }; s = { n: null, sig: null }; Function('_result', m.pp)(s); S[m.k] = s; }
  const responses = m.requests.map((r) => {
    const f = s[r.type];
    if (!f) return { type: 'error', error: 'Failed to extract ' + r.type + ' function' };
    try { const data = {}; for (const c of r.challenges) data[c] = f(c); return { type: 'result', data }; }
    catch (e) { return { type: 'error', error: String(e) }; }
  });
  return { type: 'result', responses };
}
for await (const chunk of Deno.stdin.readable) {
  buf += dec.decode(chunk, { stream: true }); let i;
  while ((i = buf.indexOf('\n')) >= 0) {
    const line = buf.slice(0, i); buf = buf.slice(i + 1); let out;
    try { out = solve(JSON.parse(line)); } catch (e) { out = { type: 'error', error: String(e) }; }
    const b = enc.encode(JSON.stringify(out) + '\n'); let o = 0;
    while (o < b.length) o += await Deno.stdout.write(b.subarray(o));
  }
}
