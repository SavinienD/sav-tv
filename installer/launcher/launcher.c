/* Sav TV : lanceur "<nom>.exe" -> "<dossier>\..\python\python.exe" -m <module> <arguments>.
   Le processus python est placé dans un job (KILL_ON_JOB_CLOSE) : tuer le lanceur tue aussi python. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

static const wchar_t *module_for(const wchar_t *stem) {
    if (_wcsicmp(stem, L"yt-dlp") == 0) return L"yt_dlp";
    if (_wcsicmp(stem, L"streamlink") == 0) return L"streamlink";
    return NULL;
}

static const wchar_t *skip_argv0(const wchar_t *c) {
    if (*c == L'"') { c++; while (*c && *c != L'"') c++; if (*c) c++; }
    else { while (*c && *c != L' ' && *c != L'\t') c++; }
    while (*c == L' ' || *c == L'\t') c++;
    return c;
}

int wmain(void) {
    wchar_t self[MAX_PATH * 2], dir[MAX_PATH * 2], stem[MAX_PATH], py[MAX_PATH * 2];
    DWORD n = GetModuleFileNameW(NULL, self, MAX_PATH * 2);
    if (n == 0 || n >= MAX_PATH * 2) return 120;
    wcscpy_s(dir, MAX_PATH * 2, self);
    wchar_t *bs = wcsrchr(dir, L'\\'); if (!bs) return 121;
    wcscpy_s(stem, MAX_PATH, bs + 1); *bs = 0;
    wchar_t *dot = wcsrchr(stem, L'.'); if (dot) *dot = 0;
    const wchar_t *mod = module_for(stem);
    if (!mod) { fwprintf(stderr, L"lanceur Sav TV : nom inconnu %ls\n", stem); return 122; }
    if (swprintf_s(py, MAX_PATH * 2, L"%ls\\..\\python\\python.exe", dir) < 0) return 123;
    const wchar_t *rest = skip_argv0(GetCommandLineW());
    size_t len = wcslen(py) + wcslen(mod) + wcslen(rest) + 32;
    wchar_t *cmd = (wchar_t *)HeapAlloc(GetProcessHeap(), 0, len * sizeof(wchar_t));
    if (!cmd) return 124;
    swprintf_s(cmd, len, L"\"%ls\" -m %ls %ls", py, mod, rest);

    HANDLE job = CreateJobObjectW(NULL, NULL);
    if (job) {
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION li;
        ZeroMemory(&li, sizeof li);
        li.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK;
        SetInformationJobObject(job, JobObjectExtendedLimitInformation, &li, sizeof li);
    }
    SetConsoleCtrlHandler(NULL, TRUE);
    STARTUPINFOW si; PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof si); si.cb = sizeof si;
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    si.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE);
    si.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    if (!CreateProcessW(NULL, cmd, NULL, NULL, TRUE, CREATE_SUSPENDED, NULL, NULL, &si, &pi)) {
        fwprintf(stderr, L"lanceur Sav TV : impossible de lancer %ls (erreur %lu)\n", py, GetLastError());
        return 125;
    }
    if (job) AssignProcessToJobObject(job, pi.hProcess);
    ResumeThread(pi.hThread); CloseHandle(pi.hThread);
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 1; GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    return (int)code;
}
