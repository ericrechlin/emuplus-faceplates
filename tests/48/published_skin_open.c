// Drive the shipped executable's File > New chooser without linking Emu48.
#include <stdio.h>
#include <string.h>
#include <windows.h>
#include "RESOURCE.H"

typedef struct {
    DWORD pid;
    const char *class_name;
    const char *caption;
    HWND result;
} WindowSearch;

static BOOL CALLBACK find_window(HWND window, LPARAM data)
{
    WindowSearch *search = (WindowSearch *)data;
    char caption[256], class_name[32];
    DWORD pid;
    GetWindowThreadProcessId(window, &pid);
    if (pid != search->pid || !IsWindowVisible(window))
        return TRUE;
    GetClassNameA(window, class_name, sizeof(class_name));
    GetWindowTextA(window, caption, sizeof(caption));
    if (strcmp(class_name, search->class_name) ||
        (search->caption && !strstr(caption, search->caption)))
        return TRUE;
    search->result = window;
    return FALSE;
}

static HWND window_for(DWORD pid, const char *class_name, const char *caption)
{
    WindowSearch search = {pid, class_name, caption, NULL};
    EnumWindows(find_window, (LPARAM)&search);
    return search.result;
}

static HWND wait_for(PROCESS_INFORMATION process, const char *class_name, const char *caption)
{
    for (unsigned tries = 0; tries < 600; ++tries) {
        HWND window = window_for(process.dwProcessId, class_name, caption);
        if (window)
            return window;
        if (WaitForSingleObject(process.hProcess, 50) == WAIT_OBJECT_0)
            break;
    }
    return NULL;
}

static int open_skin(PROCESS_INFORMATION process, const char *wanted)
{
    const char *chooser = "Choose Your KML Script";
    HWND dialog = wait_for(process, "#32770", chooser);
    if (!dialog) {
        puts("Startup chooser did not open");
        return 1;
    }
    HWND main_window = GetWindow(dialog, GW_OWNER);
    SendMessageA(dialog, WM_COMMAND, IDCANCEL, 0);
    PostMessageA(main_window, WM_COMMAND, ID_FILE_NEW, 0);
    dialog = wait_for(process, "#32770", chooser);
    if (!dialog) {
        puts("File > New chooser did not open");
        return 1;
    }
    HWND combo = GetDlgItem(dialog, IDC_KMLSCRIPT);
    LRESULT index = SendMessageA(combo, CB_FINDSTRINGEXACT, (WPARAM)-1, (LPARAM)wanted);
    if (index == CB_ERR) {
        printf("Missing chooser entry: %s\n", wanted);
        return 1;
    }
    SendMessageA(combo, CB_SETCURSEL, index, 0);
    PostMessageA(dialog, WM_COMMAND, IDOK, 0);

    for (unsigned tries = 0; tries < 600; ++tries) {
        dialog = window_for(process.dwProcessId, "#32770", "KML Script Compilation Result");
        if (dialog) {
            char log[16384] = "";
            HWND edit = GetDlgItem(dialog, IDC_KMLLOG);
            SendMessageA(edit, WM_GETTEXT, sizeof(log), (LPARAM)log);
            printf("%s\n", log);
            BOOL compiled = IsWindowEnabled(GetDlgItem(dialog, IDOK));
            SendMessageA(dialog, WM_COMMAND, compiled ? IDOK : IDCANCEL, 0);
            if (!compiled) {
                printf("FAIL %s: KML compilation failed\n", wanted);
                return 1;
            }
            break;
        }
        if (window_for(process.dwProcessId, "CEmu48", "Untitled"))
            break;
        if (WaitForSingleObject(process.hProcess, 50) == WAIT_OBJECT_0)
            break;
    }
    if (!wait_for(process, "CEmu48", "Untitled")) {
        printf("FAIL %s: no calculator document opened\n", wanted);
        return 1;
    }
    printf("PASS %s\n", wanted);
    return 0;
}

int main(int argc, char **argv)
{
    STARTUPINFOA startup = {.cb = sizeof(startup)};
    int failed = 0;
    if (argc < 2) {
        fputs("Usage: published_skin_open.exe TITLE [TITLE ...]\n", stderr);
        return 2;
    }
    setvbuf(stdout, NULL, _IONBF, 0);
    for (int i = 1; i < argc; ++i) {
        PROCESS_INFORMATION process;
        if (!CreateProcessA(".\\Emu48Plus.exe", NULL, NULL, NULL, FALSE, 0, NULL, NULL, &startup, &process)) {
            fprintf(stderr, "Could not launch packaged Emu48Plus.exe (Win32 error %lu)\n", GetLastError());
            return 2;
        }
        failed |= open_skin(process, argv[i]);
        TerminateProcess(process.hProcess, 0);
        WaitForSingleObject(process.hProcess, 5000);
        CloseHandle(process.hThread);
        CloseHandle(process.hProcess);
    }
    return failed;
}
