// Drive the shipped executable's File > New chooser without linking Emu42.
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

static BOOL has_title(HWND window, const char *expected)
{
    char caption[MAX_PATH + 32];
    GetWindowTextA(window, caption, sizeof(caption));
    if (strcmp(caption, expected) == 0)
        return TRUE;
    printf("Expected title [%s], got [%s]\n", expected, caption);
    return FALSE;
}

// Save As opens only if the emulator actually has a running document.
// Its caption alone cannot distinguish a new calculator from an empty window.
static BOOL running_document(PROCESS_INFORMATION process, HWND window)
{
    PostMessageA(window, WM_COMMAND, ID_FILE_SAVEAS, 0);
    HWND dialog = wait_for(process, "#32770", "Save");
    if (!dialog)
        return FALSE;
    SendMessageA(dialog, WM_COMMAND, IDCANCEL, 0);
    return TRUE;
}

static BOOL enable_photo_scaling(PROCESS_INFORMATION process, HWND window)
{
    PostMessageA(window, WM_COMMAND, ID_VIEW_SETTINGS, 0);
    HWND settings = wait_for(process, "#32770", "Settings");
    if (!settings)
        return FALSE;
    CheckDlgButton(settings, IDC_ALLOWSCALING, BST_CHECKED);
    CheckDlgButton(settings, IDC_LOCKPROPORTIONS, BST_UNCHECKED);
    CheckDlgButton(settings, IDC_SNAPTOINTEGER, BST_UNCHECKED);
    CheckDlgButton(settings, IDC_ALLOWDIGITSPACINGSTRETCHING, BST_CHECKED);
    SendMessageA(settings, WM_COMMAND, IDOK, 0);
    return TRUE;
}

enum PhotoPass { CATALOG, SELECT_ZOOM, RESTORE_ZOOM, RESTORE_STRETCH };

static BOOL photo_window(HWND window, const char *title, enum PhotoPass pass, RECT *saved)
{
    RECT client, outer;
    GetClientRect(window, &client);
    if (pass == CATALOG) {
        // Allow Scaling is on in a new installation, so the first window is resizable.
        printf("%s, first window, %ldx%ld at %u DPI\n", title, client.right, client.bottom, GetDpiForWindow(window));
        return (GetWindowLongA(window, GWL_STYLE) & WS_THICKFRAME) != 0;
    }
    if (!(GetWindowLongA(window, GWL_STYLE) & WS_THICKFRAME))
        return FALSE;
    if (pass != SELECT_ZOOM && !EqualRect(&client, saved)) {
        printf("Expected restored %ldx%ld, got %ldx%ld\n",
               saved->right, saved->bottom, client.right, client.bottom);
        return FALSE;
    }
    printf("%s, %s, %ldx%ld at %u DPI\n", title,
           pass == SELECT_ZOOM ? "resizable" : pass == RESTORE_ZOOM ? "restored zoom" : "restored stretch",
           client.right, client.bottom, GetDpiForWindow(window));
    if (pass == SELECT_ZOOM) {
        SendMessageA(window, WM_COMMAND, ID_VIEW_ZOOMOUT, 0);
        GetClientRect(window, saved);
        if (EqualRect(saved, &client)) {
            SendMessageA(window, WM_COMMAND, ID_VIEW_ZOOMIN, 0);
            GetClientRect(window, saved);
        }
        return !EqualRect(saved, &client);
    }
    if (pass == RESTORE_ZOOM) {
        GetWindowRect(window, &outer);
        outer.right += 700 - client.right;
        outer.bottom += 610 - client.bottom;
        SendMessageA(window, WM_ENTERSIZEMOVE, 0, 0);
        SendMessageA(window, WM_SIZING, WMSZ_BOTTOMRIGHT, (LPARAM)&outer);
        SetWindowPos(window, NULL, 0, 0, outer.right - outer.left, outer.bottom - outer.top,
                     SWP_NOMOVE | SWP_NOZORDER);
        SendMessageA(window, WM_EXITSIZEMOVE, 0, 0);
        GetClientRect(window, saved);
        return saved->right == 700 && saved->bottom == 610;
    }
    SendMessageA(window, WM_SYSCOMMAND, SC_MAXIMIZE, 0);
    if (!IsZoomed(window))
        return FALSE;
    RedrawWindow(window, NULL, NULL, RDW_INVALIDATE | RDW_UPDATENOW);
    SendMessageA(window, WM_SYSCOMMAND, SC_RESTORE, 0);
    return !IsZoomed(window);
}

static int open_skin(PROCESS_INFORMATION process, const char *wanted, int index_wanted, int title_count, enum PhotoPass pass, RECT *saved)
{
    const char *chooser = "Choose Your KML Script";
    HWND dialog = wait_for(process, "#32770", chooser);
    if (!dialog) {
        puts("Startup chooser did not open");
        return 1;
    }
    if (index_wanted == 0 && pass == CATALOG) {
        HWND choices = GetDlgItem(dialog, IDC_KMLSCRIPT);
        LRESULT initial = SendMessageA(choices, CB_GETCURSEL, 0, 0);
        WCHAR selected[256];
        if (initial == CB_ERR || SendMessageW(choices, CB_GETLBTEXTLEN, initial, 0) >= (LRESULT)(sizeof selected / sizeof *selected))
            return 1;
        SendMessageW(choices, CB_GETLBTEXT, initial, (LPARAM)selected);
        if (!wcsstr(selected, L", Adaptive") || wcschr(selected, L'(')) {
            printf("Wrong first-open selection: %ls\n", selected);
            return 1;
        }
        printf("Initial selection %ls\n", selected);
    }
    HWND main_window = GetWindow(dialog, GW_OWNER);
    if (!has_title(main_window, "Untitled - Emu42+"))
        return 1;
    SendMessageA(dialog, WM_COMMAND, IDCANCEL, 0);
    if (index_wanted == 0 && pass == SELECT_ZOOM && !enable_photo_scaling(process, main_window))
        return 1;
    PostMessageA(main_window, WM_COMMAND, ID_FILE_NEW, 0);
    dialog = wait_for(process, "#32770", chooser);
    if (!dialog) {
        puts("File > New chooser did not open");
        return 1;
    }
    HWND combo = GetDlgItem(dialog, IDC_KMLSCRIPT);
    LRESULT index = SendMessageA(combo, CB_FINDSTRINGEXACT, (WPARAM)-1, (LPARAM)wanted);
    LRESULT count = SendMessageA(combo, CB_GETCOUNT, 0, 0);
    if (count != title_count || index == CB_ERR) {
        printf("Expected %s (test %d of %d), got index %ld of %ld\n",
               wanted, index_wanted, title_count, (long)index, (long)count);
        return 1;
    }
    SendMessageA(combo, CB_SETCURSEL, index, 0);
    PostMessageA(dialog, WM_COMMAND, IDOK, 0);

    dialog = wait_for(process, "#32770", "KML Script Compilation Result");
    if (!dialog) {
        printf("FAIL %s: missing KML result\n", wanted);
        return 1;
    }
    char log[16384] = "";
    SendDlgItemMessageA(dialog, IDC_KMLLOG, WM_GETTEXT, sizeof(log), (LPARAM)log);
    printf("%s\n", log);
    if (!strstr(log, wanted) || !strstr(log, ".ROM loaded.") || !IsWindowEnabled(GetDlgItem(dialog, IDOK)))
        return 1;
    if (pass == RESTORE_STRETCH)
        RedrawWindow(main_window, NULL, NULL, RDW_INVALIDATE | RDW_UPDATENOW);
    SendMessageA(dialog, WM_COMMAND, IDOK, 0);
    if (!running_document(process, main_window) || !has_title(main_window, "Untitled - Emu42+")) {
        printf("FAIL %s: no running calculator document\n", wanted);
        return 1;
    }
    if (strstr(wanted, ", Photo")) {
        if (!photo_window(main_window, wanted, pass, saved)) {
            printf("FAIL %s: Photo window mode %d\n", wanted, pass);
            return 1;
        }
        // Queue Save As behind the key events. The chooser proves that
        // the document still responds after first paint and input.
        RedrawWindow(main_window, NULL, NULL, RDW_INVALIDATE | RDW_UPDATENOW);
        if (!PostMessageA(main_window, WM_KEYDOWN, '1', 0) ||
            !PostMessageA(main_window, WM_KEYUP, '1', 0) ||
            !running_document(process, main_window)) {
            printf("FAIL %s: calculator stopped after first paint\n", wanted);
            return 1;
        }
    }
    BOOL paired = strstr(wanted,", Adaptive") && !strstr(wanted,"19BII") && !strstr(wanted,"28S");
    RECT before, rotated, back;
    GetClientRect(main_window,&before);
    SendMessageA(main_window,WM_COMMAND,ID_VIEW_ROTATE,0);
    GetClientRect(main_window,&rotated);
    SendMessageA(main_window,WM_COMMAND,ID_VIEW_ROTATE,0);
    GetClientRect(main_window,&back);
    BOOL changed = (before.right > before.bottom) != (rotated.right > rotated.bottom);
    if (paired != changed || !EqualRect(&before,&back)) {
        printf("FAIL %s: rotation round trip %ldx%ld -> %ldx%ld -> %ldx%ld\n",
               wanted,before.right,before.bottom,rotated.right,rotated.bottom,back.right,back.bottom);
        return 1;
    }
    printf("PASS %s\n", wanted);
    return 0;
}

int main(int argc, char **argv)
{
    STARTUPINFOA startup = {.cb = sizeof(startup)};

    if (argc < 2) {
        fputs("Usage: published_skin_open.exe [--photo-windows] TITLE [TITLE ...]\n", stderr);
        return 2;
    }
    setvbuf(stdout, NULL, _IONBF, 0);
    BOOL photos = !strcmp(argv[1], "--photo-windows");
    if (photos && argc < 3)
        return 2;
    SetProcessDPIAware();
    for (int i = photos ? 2 : 1; i < argc; ++i) {
        RECT saved = {0};
        enum PhotoPass first = photos ? SELECT_ZOOM : CATALOG;
        enum PhotoPass last = photos ? RESTORE_STRETCH : CATALOG;
        for (enum PhotoPass pass = first; pass <= last; ++pass) {
            PROCESS_INFORMATION process;
            if (!CreateProcessA(".\\Emu42Plus.exe", NULL, NULL, NULL, FALSE, 0, NULL, NULL, &startup, &process)) {
                fprintf(stderr, "Could not launch packaged Emu42Plus.exe (Win32 error %lu)\n", GetLastError());
                return 2;
            }
            // The chooser always contains the full published catalog, including in a Photo-only run.
            int failed = open_skin(process, argv[i], i - (photos ? 2 : 1), photos ? 97 : argc - 1, pass, &saved);
            TerminateProcess(process.hProcess, 0);
            WaitForSingleObject(process.hProcess, 5000);
            CloseHandle(process.hThread);
            CloseHandle(process.hProcess);
            if (failed)
                return failed;
        }
    }
    return 0;
}
