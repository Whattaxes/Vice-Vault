/* Vice Vault for Windows: the app's launcher (Vice Vault; GNU GPL v3, see LICENSE and NOTICE).
 * Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage). A modified version, not the official one.
 *
 * Starts Vice Vault's engine (runtime\pythonw.exe app\engine\main.py) hidden, with a fresh session token, and shows
 * the editor in its own window: Microsoft Edge in app mode (no tabs, no address bar) with its own profile, or the
 * default browser when Edge is missing. Closing the window ends the engine: it holds a pipe as its standard input
 * (SAVEGARAGE_LIFELINE=stdin) and sits in a job object that is killed with this process.
 * "ViceVault.exe --phone" starts phone mode (main.py --phone): a phone on the same Wi-Fi can use it too. */
#define WIN32_LEAN_AND_MEAN
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <shellapi.h>
#include <shlobj.h>
#include <bcrypt.h>
#include <wchar.h>
#include <stdio.h>
#include <string.h>

#define TITLE L"Vice Vault"

static DWORD g_pid; static int g_seen;
static BOOL CALLBACK has_window(HWND h, LPARAM lp) {
    DWORD pid = 0; GetWindowThreadProcessId(h, &pid);
    if (!IsWindowVisible(h) || GetWindow(h, GW_OWNER) != NULL) return TRUE;
    wchar_t cls[64] = L"", title[128] = L"";
    GetClassNameW(h, cls, 64); GetWindowTextW(h, title, 128);
    /* the app window: Edge's process we started, or (Edge handed the window to one already running) a Chromium window
       titled exactly as Vice Vault's page (an app window: a browser window's title has more in it) */
    /* only the app window itself counts: Edge keeps other visible top-level windows of its own (and may keep running in
       the background), which would keep Vice Vault open after its window was closed */
    RECT rc; GetWindowRect(h, &rc);
    if (wcsncmp(cls, L"Chrome_WidgetWin_", 17) == 0 && wcsncmp(title, L"Vice Vault", 10) == 0 && wcsstr(title, L"Edge") == NULL
        && (pid == g_pid || wcscmp(title, L"Vice Vault") == 0) && rc.right - rc.left > 200 && rc.bottom - rc.top > 150) { *(int *)lp = 1; return FALSE; }
    return TRUE;
}

static BOOL CALLBACK close_window(HWND h, LPARAM lp) {
    int hit = 0;
    has_window(h, (LPARAM)&hit);
    if (hit) PostMessageW(h, WM_CLOSE, 0, 0);
    (void)lp;
    return TRUE;
}

/* An update the engine downloaded and checked (vvupdate.py writes <data>\update\pending.json and ends): its installer
   runs from here, after the engine and its window are gone, so nothing has to outlive the engine's job. Only an
   installer inside <data>\update named ViceVault-Setup-*.exe is run. */
static int file_exists(const wchar_t *p);
static void run_pending_update(const wchar_t *data, HANDLE mtx) {
    wchar_t pend[MAX_PATH], upd[MAX_PATH];
    _snwprintf(upd, MAX_PATH, L"%s\\update\\", data);
    _snwprintf(pend, MAX_PATH, L"%s\\update\\pending.json", data);
    HANDLE f = CreateFileW(pend, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE) return;
    char buf[4096]; DWORD n = 0;
    BOOL ok = ReadFile(f, buf, sizeof buf - 1, &n, NULL);
    CloseHandle(f);
    DeleteFileW(pend);                                     /* tried once: a failed install isn't retried at every close */
    if (!ok) return;
    buf[n] = 0;
    char *k = strstr(buf, "\"installer\"");
    if (!k) return;
    k = strchr(k + 11, '"');
    if (!k) return;
    k++;
    char path8[1024]; int j = 0;
    for (; *k && *k != '"' && j < 1000; k++) {             /* the JSON string, with \\ for each backslash */
        if (*k == '\\' && k[1]) { k++; if (*k != '\\' && *k != '/') return; }
        path8[j++] = *k;
    }
    path8[j] = 0;
    wchar_t inst[MAX_PATH];
    if (!MultiByteToWideChar(CP_UTF8, 0, path8, -1, inst, MAX_PATH)) return;
    const wchar_t *name = wcsrchr(inst, L'\\');
    if (_wcsnicmp(inst, upd, wcslen(upd)) != 0 || !name || wcschr(inst + wcslen(upd), L'\\') || wcsstr(inst, L"..")
        || _wcsnicmp(name + 1, L"ViceVault-Setup-", 16) != 0 || _wcsicmp(inst + wcslen(inst) - 4, L".exe") != 0 || !file_exists(inst))
        return;
    if (mtx) { ReleaseMutex(mtx); CloseHandle(mtx); }   /* the installer waits for this to go */
    wchar_t cl[MAX_PATH + 32];
    _snwprintf(cl, MAX_PATH + 32, L"\"%s\" /S /UPDATE", inst);
    STARTUPINFOW si; ZeroMemory(&si, sizeof si); si.cb = sizeof si;
    PROCESS_INFORMATION pi;
    if (CreateProcessW(inst, cl, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) { CloseHandle(pi.hThread); CloseHandle(pi.hProcess); }
}

static void fail(const wchar_t *msg) { MessageBoxW(NULL, msg, TITLE, MB_OK | MB_ICONERROR); ExitProcess(1); }

static int port_open(int port) {
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return 0;
    struct sockaddr_in a; ZeroMemory(&a, sizeof a);
    a.sin_family = AF_INET; a.sin_port = htons((u_short)port); a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    int ok = connect(s, (struct sockaddr *)&a, sizeof a) == 0;
    closesocket(s);
    return ok;
}

static int file_exists(const wchar_t *p) { DWORD a = GetFileAttributesW(p); return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY); }

static int find_edge(wchar_t *out, DWORD n) {
    const wchar_t *keys[] = {L"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\msedge.exe"};
    HKEY roots[] = {HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE};
    for (int r = 0; r < 2; r++) {
        DWORD sz = n * sizeof(wchar_t);
        if (RegGetValueW(roots[r], keys[0], NULL, RRF_RT_REG_SZ, NULL, out, &sz) == ERROR_SUCCESS && file_exists(out)) return 1;
    }
    const wchar_t *envs[] = {L"ProgramFiles(x86)", L"ProgramFiles", L"LOCALAPPDATA"};
    for (int i = 0; i < 3; i++) {
        wchar_t base[MAX_PATH];
        if (!GetEnvironmentVariableW(envs[i], base, MAX_PATH)) continue;
        _snwprintf(out, n, L"%s\\Microsoft\\Edge\\Application\\msedge.exe", base);
        if (file_exists(out)) return 1;
    }
    return 0;
}

int WINAPI wWinMain(HINSTANCE hi, HINSTANCE prev, PWSTR cmd, int show) {
    (void)hi; (void)prev; (void)show;
    int phone = cmd && wcsstr(cmd, L"--phone") != NULL;

    HANDLE mtx = CreateMutexW(NULL, TRUE, L"Local\\ViceVaultApp");
    if (GetLastError() == ERROR_ALREADY_EXISTS) {
        MessageBoxW(NULL, L"Vice Vault is already open. Close its window first to start it again.", TITLE, MB_OK | MB_ICONINFORMATION);
        return 0;
    }

    WSADATA wsa; WSAStartup(MAKEWORD(2, 2), &wsa);

    wchar_t dir[MAX_PATH], py[MAX_PATH], mainpy[MAX_PATH];
    GetModuleFileNameW(NULL, dir, MAX_PATH);
    wchar_t *slash = wcsrchr(dir, L'\\'); if (slash) *slash = 0;
    _snwprintf(py, MAX_PATH, L"%s\\runtime\\pythonw.exe", dir);
    _snwprintf(mainpy, MAX_PATH, L"%s\\app\\engine\\main.py", dir);
    if (!file_exists(py) || !file_exists(mainpy))
        fail(L"Vice Vault's files are missing or incomplete. Install Vice Vault again.");

    /* the user's folder for the log and the window's own Edge profile */
    wchar_t local[MAX_PATH], data[MAX_PATH], logp[MAX_PATH], prof[MAX_PATH];
    if (!GetEnvironmentVariableW(L"LOCALAPPDATA", local, MAX_PATH)) fail(L"LOCALAPPDATA is not set.");
    _snwprintf(data, MAX_PATH, L"%s\\ViceVault", local);
    CreateDirectoryW(data, NULL);
    _snwprintf(logp, MAX_PATH, L"%s\\engine.log", data);
    _snwprintf(prof, MAX_PATH, L"%s\\ViceVault-Window", local);

    /* a port: 8423 (VICE), or the next free one when another Vice Vault (the zip) is already on it */
    int port = 8423;
    while (port_open(port) && port < 8440) port++;
    if (port_open(port)) fail(L"Ports 8423 to 8440 are all in use on this PC. Close the other Vice Vault or Save Garage and try again.");

    /* a fresh session token: 32 random bytes as hex */
    unsigned char rnd[32]; wchar_t token[65];
    if (BCryptGenRandom(NULL, rnd, sizeof rnd, BCRYPT_USE_SYSTEM_PREFERRED_RNG) != 0) fail(L"Could not make a session token.");
    for (int i = 0; i < 32; i++) _snwprintf(token + 2 * i, 3, L"%02x", rnd[i]);
    token[64] = 0;

    wchar_t portS[16]; _snwprintf(portS, 16, L"%d", port);
    SetEnvironmentVariableW(L"SAVEGARAGE_DESKTOP", L"1");
    SetEnvironmentVariableW(L"SAVEGARAGE_TOKEN", token);
    SetEnvironmentVariableW(L"SAVEGARAGE_PORT", portS);
    SetEnvironmentVariableW(L"SAVEGARAGE_NO_BROWSER", L"1");                      /* the window below shows the editor */
    SetEnvironmentVariableW(L"VICEVAULT_PHONE_PAGE", phone ? L"1" : NULL);         /* phone mode: its QR page in the browser */
    SetEnvironmentVariableW(L"SAVEGARAGE_LIFELINE", L"stdin");
    SetEnvironmentVariableW(L"VICEVAULT_APP", L"1");                               /* and ends when its page is gone (page_watch) */
    SetEnvironmentVariableW(L"SAVEGARAGE_SHELL", L"windows-vv/0.2.7");
    SetEnvironmentVariableW(L"PYTHONNOUSERSITE", L"1");
    SetEnvironmentVariableW(L"PYTHONIOENCODING", L"utf-8");
    SetEnvironmentVariableW(L"VICEVAULT_PHONE", phone ? L"1" : NULL);

    /* the lifeline: the engine's stdin; the write end stays here and closes when this process ends */
    SECURITY_ATTRIBUTES sa = {sizeof sa, NULL, TRUE};
    HANDLE rd, wr;
    if (!CreatePipe(&rd, &wr, &sa, 0)) fail(L"Could not start Vice Vault (pipe).");
    SetHandleInformation(wr, HANDLE_FLAG_INHERIT, 0);
    HANDLE logh = CreateFileW(logp, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);

    HANDLE job = CreateJobObjectW(NULL, NULL);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION jl; ZeroMemory(&jl, sizeof jl);
    /* the engine dies with this launcher; a program it starts on purpose to outlive it (the update's installer,
       CREATE_BREAKAWAY_FROM_JOB in vvupdate.py) may leave the job */
    jl.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_BREAKAWAY_OK;
    SetInformationJobObject(job, JobObjectExtendedLimitInformation, &jl, sizeof jl);

    wchar_t cl[4 * MAX_PATH];
    _snwprintf(cl, 4 * MAX_PATH, L"\"%s\" -X utf8 \"%s\" --no-browser%s", py, mainpy, phone ? L" --phone" : L"");
    STARTUPINFOW si; ZeroMemory(&si, sizeof si); si.cb = sizeof si;
    si.dwFlags = STARTF_USESTDHANDLES; si.hStdInput = rd;
    si.hStdOutput = logh != INVALID_HANDLE_VALUE ? logh : NULL; si.hStdError = si.hStdOutput;
    PROCESS_INFORMATION pi;
    wchar_t appdir[MAX_PATH]; _snwprintf(appdir, MAX_PATH, L"%s\\app", dir);
    if (!CreateProcessW(py, cl, NULL, NULL, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED, NULL, appdir, &si, &pi))
        fail(L"Could not start Vice Vault's engine.");
    AssignProcessToJobObject(job, pi.hProcess);
    ResumeThread(pi.hThread);
    CloseHandle(pi.hThread); CloseHandle(rd);

    /* wait for the engine to listen (up to 90 s: the first start compiles Python files) */
    int up = 0;
    for (int i = 0; i < 900 && !up; i++) {
        if (WaitForSingleObject(pi.hProcess, 100) == WAIT_OBJECT_0) break;
        up = port_open(port);
    }
    if (!up) {
        wchar_t msg[600];
        _snwprintf(msg, 600, L"Vice Vault's engine didn't start. The details are in:\n%s", logp);
        fail(msg);
    }

    wchar_t url[256];
    _snwprintf(url, 256, L"http://127.0.0.1:%d/?sg_token=%s", port, token);
    wchar_t edge[MAX_PATH];
    if (find_edge(edge, MAX_PATH)) {
        wchar_t ecl[2048];
        _snwprintf(ecl, 2048, L"\"%s\" --app=%s --user-data-dir=\"%s\" --no-first-run --no-default-browser-check "
                   L"--disable-background-mode --disable-features=msEdgeSidebarV2,msHubApps,msEdgeStartupBoost --window-size=1440,920", edge, url, prof);
        STARTUPINFOW es; ZeroMemory(&es, sizeof es); es.cb = sizeof es;
        PROCESS_INFORMATION ep;
        if (CreateProcessW(edge, ecl, NULL, NULL, FALSE, CREATE_SUSPENDED, NULL, NULL, &es, &ep)) {
            AssignProcessToJobObject(job, ep.hProcess);      /* Edge (its own profile only) ends with Vice Vault too */
            ResumeThread(ep.hThread);
            /* wait for the window to close: Edge's process ends, or (when Edge keeps running in the background) its
               window is gone for a few seconds; or the engine ends (Quit), and the window goes with it */
            g_pid = ep.dwProcessId;
            int gone = 0, waited = 0, edge_alive = 1;
            for (;;) {
                if (WaitForSingleObject(pi.hProcess, 1000) == WAIT_OBJECT_0) {          /* the engine ended (Quit, an update) */
                    EnumWindows(close_window, 0);                                        /* its window closes too, */
                    if (edge_alive && WaitForSingleObject(ep.hProcess, 3000) != WAIT_OBJECT_0)
                        TerminateProcess(ep.hProcess, 0);                                /* or is ended */
                    break;
                }
                if (edge_alive && WaitForSingleObject(ep.hProcess, 0) == WAIT_OBJECT_0) edge_alive = 0;
                int vis = 0; EnumWindows(has_window, (LPARAM)&vis);
                if (vis) { g_seen = 1; gone = 0; }
                else if (g_seen && ++gone >= 3) {                                       /* the window closed */
                    if (edge_alive) TerminateProcess(ep.hProcess, 0);                    /* no Edge left behind */
                    break;
                }
                else if (!g_seen && ++waited >= 60) {                                   /* no window seen at all */
                    MessageBoxW(NULL, L"Vice Vault is running. Its page is at the address in your browser.\n\nPress OK to close Vice Vault.",
                                TITLE, MB_OK | MB_ICONINFORMATION);
                    break;
                }
            }
            CloseHandle(ep.hThread); CloseHandle(ep.hProcess);
        } else edge[0] = 0;
    } else edge[0] = 0;
    if (!edge[0]) {
        ShellExecuteW(NULL, L"open", url, NULL, NULL, SW_SHOWNORMAL);
        MessageBoxW(NULL, L"Vice Vault is open in your browser.\n\nKeep this message open while you use it. Press OK to close Vice Vault.",
                    TITLE, MB_OK | MB_ICONINFORMATION);
    }
    CloseHandle(wr);                                             /* the lifeline: the engine exits */
    if (WaitForSingleObject(pi.hProcess, 8000) != WAIT_OBJECT_0) TerminateProcess(pi.hProcess, 0);
    CloseHandle(job);
    run_pending_update(data, mtx);                               /* an update the engine got ready: install it now */
    return 0;
}
