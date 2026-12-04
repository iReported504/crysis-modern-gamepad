/*
 * Mando Moderno / Modern Gamepad mod for Crysis: the controller filter (xinput1_3.dll).
 *
 * Crysis reads the controller through xinput1_3.dll. Placed in Bin32/Bin64,
 * this DLL gets loaded instead of the Windows one: it forwards EVERY call to
 * the real xinput1_3.dll in the Windows system folder (System32) and changes
 * just one thing, the L3 button, to make tap-to-sprint work (see filter_logic.h).
 *
 * When it loads, it also reads MandoModerno.ini and writes
 * Game\MandoModerno_options.cfg with the aim and crouch options, which the
 * game applies itself.
 *
 * - It doesn't modify any game or Windows files.
 * - Only Crysis loads it (because it sits in the game's folder).
 * - If the Windows xinput DLL can't be found, the game simply won't see the controller.
 * - To remove it, just delete it.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "filter_logic.h"

/* Marker that lets the uninstaller recognize this file (and leave any other xinput1_3.dll alone). */
static const char MM_MARKER[] = "MandoModerno-XInputFilter 1.3 (Crysis)";

#define MM_MAX_PADS 4

typedef DWORD(WINAPI *PFN_GET_STATE)(DWORD, MM_STATE *);
typedef DWORD(WINAPI *PFN_SET_STATE)(DWORD, void *);
typedef DWORD(WINAPI *PFN_GET_CAPS)(DWORD, DWORD, void *);
typedef void(WINAPI *PFN_ENABLE)(BOOL);
typedef DWORD(WINAPI *PFN_GET_DSOUND)(DWORD, GUID *, GUID *);
typedef DWORD(WINAPI *PFN_GET_BATTERY)(DWORD, BYTE, void *);
typedef DWORD(WINAPI *PFN_GET_KEYSTROKE)(DWORD, DWORD, void *);
typedef DWORD(WINAPI *PFN_WAIT_GUIDE)(DWORD, DWORD, void *);
typedef DWORD(WINAPI *PFN_DWORD)(DWORD);

static HMODULE g_self;
static HMODULE g_original;
static INIT_ONCE g_initOnce = INIT_ONCE_STATIC_INIT;
static SRWLOCK g_lock = SRWLOCK_INIT;
static MM_CONFIG g_cfg;
static MM_PAD g_pads[MM_MAX_PADS];
static MM_PAD g_padsEx[MM_MAX_PADS];

static PFN_GET_STATE pGetState;
static PFN_SET_STATE pSetState;
static PFN_GET_CAPS pGetCaps;
static PFN_ENABLE pEnable;
static PFN_GET_DSOUND pGetDSound;
static PFN_GET_BATTERY pGetBattery;
static PFN_GET_KEYSTROKE pGetKeystroke;
static PFN_GET_STATE pGetStateEx;
static PFN_WAIT_GUIDE pWaitGuide;
static PFN_DWORD pCancelGuide;
static PFN_DWORD pPowerOff;

/* Appends src to the end of dst (no CRT needed). Returns 0 if it doesn't fit in cap characters. */
static int mm_append(WCHAR *dst, size_t cap, const WCHAR *src)
{
    size_t n = 0;
    while (n < cap && dst[n])
        ++n;
    while (*src) {
        if (n + 1 >= cap)
            return 0;
        dst[n++] = *src++;
    }
    dst[n] = 0;
    return 1;
}

/* Strips the last component off the path (keeps the trailing slash). */
static void mm_parent_dir(WCHAR *path)
{
    WCHAR *lastSlash = NULL, *c;
    size_t n = 0;
    while (path[n])
        ++n;
    if (n > 0 && (path[n - 1] == L'\\' || path[n - 1] == L'/'))
        path[--n] = 0;
    for (c = path; *c; ++c)
        if (*c == L'\\' || *c == L'/')
            lastSlash = c;
    if (lastSlash)
        lastSlash[1] = 0;
}

/* Reads up to cap bytes from a file. Returns how many bytes were read (0 if the file doesn't exist). */
static DWORD mm_read_file(const WCHAR *path, char *buf, DWORD cap)
{
    DWORD bytesRead = 0;
    HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING,
                           FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE)
        return 0;
    if (!ReadFile(h, buf, cap, &bytesRead, NULL))
        bytesRead = 0;
    CloseHandle(h);
    return bytesRead;
}

static void mm_write_file(const WCHAR *path, const char *buf, DWORD len)
{
    DWORD written = 0;
    HANDLE h = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE)
        return; /* the folder isn't writable: the game falls back to the mod's defaults */
    WriteFile(h, buf, len, &written, NULL);
    CloseHandle(h);
}

/*
 * Reads MandoModerno.ini (in the game folder) and writes Game\MandoModerno_options.cfg,
 * which the mod's autoexec.cfg runs when the game starts (aim and crouch options).
 * Called when the filter is loaded, before the game runs autoexec.cfg.
 * It only uses basic file functions, so it's safe to call from DllMain.
 */
static void mm_load_options(void)
{
    static char text[16384];
    static char cfg[512];
    WCHAR root[MAX_PATH], path[MAX_PATH];
    DWORD n, i;
    unsigned int cfgLen;
    int unchanged;

    mm_default_config(&g_cfg);
    n = GetModuleFileNameW(g_self, root, MAX_PATH);
    if (n == 0 || n >= MAX_PATH)
        return;
    mm_parent_dir(root); /* ...\Crysis\Bin64\ */
    mm_parent_dir(root); /* ...\Crysis\       */

    /* 1. The player's options */
    path[0] = 0;
    if (mm_append(path, MAX_PATH, root) && mm_append(path, MAX_PATH, L"MandoModerno.ini")) {
        n = mm_read_file(path, text, sizeof(text) - 1);
        if (n >= 2 && (unsigned char)text[0] == 0xFF && (unsigned char)text[1] == 0xFE) {
            /* Saved as "Unicode" (UTF-16 LE): keep the characters whose high byte is 0 (all of ASCII). */
            DWORD j = 0;
            for (i = 2; i + 1 < n; i += 2)
                if (text[i + 1] == 0)
                    text[j++] = text[i];
            n = j;
        }
        if (n > 0)
            mm_parse_ini_text(&g_cfg, text, (unsigned int)n);
    }

    /* 2. The file for the game (only if this really is the Crysis folder) */
    path[0] = 0;
    if (!mm_append(path, MAX_PATH, root) || !mm_append(path, MAX_PATH, L"Game"))
        return;
    n = GetFileAttributesW(path);
    if (n == INVALID_FILE_ATTRIBUTES || !(n & FILE_ATTRIBUTE_DIRECTORY))
        return;
    if (!mm_append(path, MAX_PATH, L"\\MandoModerno_options.cfg"))
        return;
    cfgLen = mm_build_cfg(&g_cfg, cfg, sizeof(cfg));
    n = mm_read_file(path, text, sizeof(text));
    unchanged = (n == cfgLen);
    for (i = 0; unchanged && i < n; ++i)
        unchanged = text[i] == cfg[i];
    if (!unchanged)
        mm_write_file(path, cfg, cfgLen);
}

static BOOL CALLBACK mm_init(PINIT_ONCE once, PVOID param, PVOID *ctx)
{
    static const WCHAR *const names[] = {L"\\xinput1_3.dll", L"\\xinput1_4.dll", L"\\xinput9_1_0.dll"};
    WCHAR path[MAX_PATH];
    UINT n, i;
    (void)once;
    (void)param;
    (void)ctx;

    /* Load the system XInput: xinput1_3.dll if it's there, otherwise 1_4 or 9_1_0. */
    n = GetSystemDirectoryW(path, MAX_PATH);
    if (n == 0 || n >= MAX_PATH)
        return TRUE;
    for (i = 0; i < sizeof(names) / sizeof(names[0]) && !g_original; ++i) {
        path[n] = 0;
        if (mm_append(path, MAX_PATH, names[i]))
            g_original = LoadLibraryW(path);
        if (g_original == g_self)
            g_original = NULL; /* never forward to ourselves */
    }
    if (!g_original)
        return TRUE;

    pGetState = (PFN_GET_STATE)GetProcAddress(g_original, "XInputGetState");
    pSetState = (PFN_SET_STATE)GetProcAddress(g_original, "XInputSetState");
    pGetCaps = (PFN_GET_CAPS)GetProcAddress(g_original, "XInputGetCapabilities");
    pEnable = (PFN_ENABLE)GetProcAddress(g_original, "XInputEnable");
    pGetDSound = (PFN_GET_DSOUND)GetProcAddress(g_original, "XInputGetDSoundAudioDeviceGuids");
    pGetBattery = (PFN_GET_BATTERY)GetProcAddress(g_original, "XInputGetBatteryInformation");
    pGetKeystroke = (PFN_GET_KEYSTROKE)GetProcAddress(g_original, "XInputGetKeystroke");
    pGetStateEx = (PFN_GET_STATE)GetProcAddress(g_original, MAKEINTRESOURCEA(100));
    pWaitGuide = (PFN_WAIT_GUIDE)GetProcAddress(g_original, MAKEINTRESOURCEA(101));
    pCancelGuide = (PFN_DWORD)GetProcAddress(g_original, MAKEINTRESOURCEA(102));
    pPowerOff = (PFN_DWORD)GetProcAddress(g_original, MAKEINTRESOURCEA(103));
    return TRUE;
}

static void mm_ensure_init(void)
{
    InitOnceExecuteOnce(&g_initOnce, mm_init, NULL, NULL);
}

static void mm_filter(MM_PAD *pads, DWORD userIndex, MM_STATE *state, DWORD result)
{
    if (userIndex >= MM_MAX_PADS)
        return;
    AcquireSRWLockExclusive(&g_lock);
    if (result == ERROR_SUCCESS && state)
        mm_process(&pads[userIndex], state, GetTickCount64(), &g_cfg);
    else
        mm_reset(&pads[userIndex]); /* controller disconnected: start from scratch */
    ReleaseSRWLockExclusive(&g_lock);
}

/* ---- Exported functions (same ordinals as the original xinput1_3.dll) ---- */

DWORD WINAPI XInputGetState(DWORD userIndex, MM_STATE *state)
{
    DWORD r;
    mm_ensure_init();
    if (!pGetState)
        return ERROR_DEVICE_NOT_CONNECTED;
    r = pGetState(userIndex, state);
    mm_filter(g_pads, userIndex, state, r);
    return r;
}

DWORD WINAPI XInputGetStateEx(DWORD userIndex, MM_STATE *state)
{
    DWORD r;
    mm_ensure_init();
    if (!pGetStateEx)
        return XInputGetState(userIndex, state);
    r = pGetStateEx(userIndex, state);
    mm_filter(g_padsEx, userIndex, state, r);
    return r;
}

DWORD WINAPI XInputSetState(DWORD userIndex, void *vibration)
{
    mm_ensure_init();
    return pSetState ? pSetState(userIndex, vibration) : ERROR_DEVICE_NOT_CONNECTED;
}

DWORD WINAPI XInputGetCapabilities(DWORD userIndex, DWORD flags, void *caps)
{
    mm_ensure_init();
    return pGetCaps ? pGetCaps(userIndex, flags, caps) : ERROR_DEVICE_NOT_CONNECTED;
}

void WINAPI XInputEnable(BOOL enable)
{
    mm_ensure_init();
    if (pEnable)
        pEnable(enable);
}

DWORD WINAPI XInputGetDSoundAudioDeviceGuids(DWORD userIndex, GUID *renderGuid, GUID *captureGuid)
{
    mm_ensure_init();
    return pGetDSound ? pGetDSound(userIndex, renderGuid, captureGuid) : ERROR_DEVICE_NOT_CONNECTED;
}

DWORD WINAPI XInputGetBatteryInformation(DWORD userIndex, BYTE devType, void *info)
{
    mm_ensure_init();
    return pGetBattery ? pGetBattery(userIndex, devType, info) : ERROR_DEVICE_NOT_CONNECTED;
}

DWORD WINAPI XInputGetKeystroke(DWORD userIndex, DWORD reserved, void *keystroke)
{
    mm_ensure_init();
    return pGetKeystroke ? pGetKeystroke(userIndex, reserved, keystroke) : ERROR_DEVICE_NOT_CONNECTED;
}

DWORD WINAPI XInputWaitForGuideButton(DWORD userIndex, DWORD flags, void *data)
{
    mm_ensure_init();
    return pWaitGuide ? pWaitGuide(userIndex, flags, data) : ERROR_DEVICE_NOT_CONNECTED;
}

DWORD WINAPI XInputCancelGuideButtonWait(DWORD userIndex)
{
    mm_ensure_init();
    return pCancelGuide ? pCancelGuide(userIndex) : ERROR_DEVICE_NOT_CONNECTED;
}

DWORD WINAPI XInputPowerOffController(DWORD userIndex)
{
    mm_ensure_init();
    return pPowerOff ? pPowerOff(userIndex) : ERROR_DEVICE_NOT_CONNECTED;
}

/* Returns the mod's marker string (the uninstaller uses it, and it tells you which DLL this is). */
const char *WINAPI MandoModerno_Info(void)
{
    return MM_MARKER;
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved)
{
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        g_self = instance;
        DisableThreadLibraryCalls(instance);
        mm_load_options();
    }
    return TRUE;
}
