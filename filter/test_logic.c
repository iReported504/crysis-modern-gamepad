/* Tests for the tap-to-sprint logic and the options handling (no game or controller needed). */
#define _CRT_SECURE_NO_WARNINGS
#include <stdio.h>
#include <string.h>
#include "filter_logic.h"

#define LB 0x0100
#define RB 0x0200
#define DPAD_UP 0x0001

/* The exact header mm_build_cfg writes before the cvar lines. */
#define CFG_HEADER                                         \
    "-- Mando Moderno / Modern Gamepad (MandoModerno)\r\n" \
    "-- Options from MandoModerno.ini. Don't edit this file: the controller filter rewrites it every time the game starts.\r\n"

static MM_PAD g_pad;
static MM_CONFIG g_cfg;
static unsigned long g_packet;
static int g_checks, g_failures;

static void setup(void)
{
    mm_reset(&g_pad);
    mm_default_config(&g_cfg);
    g_packet = 100;
}

/* Runs one controller reading through the filter and returns what the game would get. */
static MM_STATE read_pad_full(unsigned long long t, unsigned long packet, unsigned short buttons, short ly,
                              unsigned char lt, unsigned char rt)
{
    MM_STATE s;
    memset(&s, 0, sizeof(s));
    s.dwPacketNumber = packet;
    s.Gamepad.wButtons = buttons;
    s.Gamepad.sThumbLY = ly;
    s.Gamepad.bLeftTrigger = lt;
    s.Gamepad.bRightTrigger = rt;
    s.Gamepad.sThumbLX = 1234;
    s.Gamepad.sThumbRX = -555;
    s.Gamepad.sThumbRY = 777;
    mm_process(&g_pad, &s, t, &g_cfg);
    return s;
}

static MM_STATE read_pad(unsigned long long t, unsigned short buttons, short ly)
{
    return read_pad_full(t, ++g_packet, buttons, ly, 0, 0);
}

static int is_sprinting(MM_STATE s)
{
    return (s.Gamepad.wButtons & MM_BTN_L3) != 0;
}

static void check(int ok, const char *what)
{
    ++g_checks;
    if (!ok) {
        ++g_failures;
        printf("  FAIL: %s\n", what);
    }
}

/* Latches tap-to-sprint while moving forward. */
static void latch_sprint(void)
{
    setup();
    read_pad(0, 0, 30000);
    read_pad(10, MM_BTN_L3, 30000);
    read_pad(80, 0, 30000);
}

/* Parsing MandoModerno.ini and building the .cfg file handed to the game. */
static MM_CONFIG parse_ini(const char *text)
{
    MM_CONFIG c;
    mm_default_config(&c);
    mm_parse_ini_text(&c, text, (unsigned int)strlen(text));
    return c;
}

static void test_options(void)
{
    MM_CONFIG c;
    char cfg[512], small[8];
    const char *eol, *marker;
    unsigned int len;

    c = parse_ini("");
    check(c.sprintWithOneTap == 1 && c.aimWithOneTap == 1 && c.crouchWithOneTap == 1,
          "empty ini: everything defaults to tap");
    check(c.holdMs == 400 && c.forwardThreshold == 25 && c.releaseMs == 250, "empty ini: default timings");

    /* Spanish keys (Mando Moderno edition) */
    c = parse_ini("; comment\r\n[MandoModerno]\r\nCorrerConUnToque=1\r\nApuntarConUnToque=0\r\nAgacharseConUnToque=0\r\n");
    check(c.sprintWithOneTap == 1 && c.aimWithOneTap == 0 && c.crouchWithOneTap == 0,
          "Spanish ini: aim and crouch set to 0");

    c = parse_ini("\xEF\xBB\xBF[MandoModerno]\napuntarconuntoque = 0\n  CorrerConUnToque =  0  \n");
    check(c.aimWithOneTap == 0 && c.sprintWithOneTap == 0, "Spanish ini with BOM, lowercase keys and extra spaces");

    c = parse_ini("MantenerMs=99999\nUmbralAvance=150\nSoltarMs=-5\n");
    check(c.holdMs == 5000 && c.forwardThreshold == 100 && c.releaseMs == 0,
          "Spanish ini: out-of-range values are clamped");

    c = parse_ini("ApuntarConUnToque=\nAgacharseConUnToque=yes\nCorrerConUnToque\n;ApuntarConUnToque=0\n");
    check(c.aimWithOneTap == 1 && c.crouchWithOneTap == 1 && c.sprintWithOneTap == 1,
          "Spanish ini: malformed or commented-out (;) lines are ignored");

    /* English keys (Modern Gamepad edition) */
    c = parse_ini("[MandoModerno]\r\nSprintWithOneTap=0\r\nAimWithOneTap=0\r\nCrouchWithOneTap=0\r\nHoldMs=1000\r\nForwardThreshold=40\r\nReleaseMs=600\r\n");
    check(c.sprintWithOneTap == 0 && c.aimWithOneTap == 0 && c.crouchWithOneTap == 0,
          "English ini: all three options set to 0");
    check(c.holdMs == 1000 && c.forwardThreshold == 40 && c.releaseMs == 600, "English ini: fine-tuning values");

    c = parse_ini("\xEF\xBB\xBF[MandoModerno]\naimwithonetap = 0\n  SPRINTWITHONETAP =  0  \n");
    check(c.aimWithOneTap == 0 && c.sprintWithOneTap == 0 && c.crouchWithOneTap == 1,
          "English ini with BOM, mixed-case keys and extra spaces");

    c = parse_ini("HoldMs=99999\nForwardThreshold=150\nReleaseMs=-5\n");
    check(c.holdMs == 5000 && c.forwardThreshold == 100 && c.releaseMs == 0,
          "English ini: out-of-range values are clamped");

    c = parse_ini("AimWithOneTap=\nCrouchWithOneTap=yes\nSprintWithOneTap\n#AimWithOneTap=0\n");
    check(c.aimWithOneTap == 1 && c.crouchWithOneTap == 1 && c.sprintWithOneTap == 1,
          "English ini: malformed or commented-out (#) lines are ignored");

    /* Both languages */
    c = parse_ini("HoldMsX=1000\nHold=1000\nXHoldMs=1000\n");
    check(c.holdMs == 400, "ini: keys that only partly match a known key are ignored");

    c = parse_ini("CorrerConUnToque=0\nSprintWithOneTap=1\nHoldMs=100\nMantenerMs=200\n");
    check(c.sprintWithOneTap == 1 && c.holdMs == 200, "ini mixing both languages: the last line wins");

    /* The .cfg file */
    c = parse_ini("ApuntarConUnToque=1\nAgacharseConUnToque=1\n");
    len = mm_build_cfg(&c, cfg, sizeof(cfg));
    check(strstr(cfg, "hud_ctrlZoomMode = 0\r\n") != NULL, "cfg: tap to aim -> hud_ctrlZoomMode = 0");
    check(strstr(cfg, "cl_crouchToggle = 1\r\n") != NULL, "cfg: tap to crouch -> cl_crouchToggle = 1");
    check(strstr(cfg, "MandoModerno") != NULL, "cfg: contains the mod's marker (MandoModerno)");
    eol = strstr(cfg, "\r\n");
    marker = strstr(cfg, "MandoModerno");
    check(eol != NULL && marker != NULL && marker < eol, "cfg: the marker is on the first line (the uninstallers check it)");
    check(strstr(cfg, "Don't edit this file") != NULL, "cfg: has the English \"Don't edit this file\" note");
    check(strcmp(cfg, CFG_HEADER "cl_crouchToggle = 1\r\nhud_ctrlZoomMode = 0\r\n") == 0,
          "cfg: exact text for tap to aim and tap to crouch");
    check(len == strlen(cfg), "cfg: the returned length matches the text");
    check(mm_build_cfg(&c, cfg, sizeof(cfg)) + 1 < sizeof(cfg), "cfg: fits in the 512-byte buffer");

    c = parse_ini("ApuntarConUnToque=0\nAgacharseConUnToque=0\n");
    mm_build_cfg(&c, cfg, sizeof(cfg));
    check(strstr(cfg, "hud_ctrlZoomMode = 1\r\n") != NULL, "cfg: hold to aim -> hud_ctrlZoomMode = 1");
    check(strstr(cfg, "cl_crouchToggle = 0\r\n") != NULL, "cfg: hold to crouch -> cl_crouchToggle = 0");
    check(strcmp(cfg, CFG_HEADER "cl_crouchToggle = 0\r\nhud_ctrlZoomMode = 1\r\n") == 0,
          "cfg: exact text for hold to aim and hold to crouch");

    c = parse_ini("AimWithOneTap=0\nCrouchWithOneTap=1\n");
    mm_build_cfg(&c, cfg, sizeof(cfg));
    check(strcmp(cfg, CFG_HEADER "cl_crouchToggle = 1\r\nhud_ctrlZoomMode = 1\r\n") == 0,
          "cfg from English keys: exact text for hold to aim and tap to crouch");

    memset(small, 'x', sizeof(small));
    len = mm_build_cfg(&c, small, sizeof(small));
    check(len == sizeof(small) - 1 && small[len] == 0 && strncmp(small, CFG_HEADER, len) == 0,
          "cfg: a buffer that's too small gets truncated text, still null-terminated");
    small[0] = 'x';
    check(mm_build_cfg(&c, small, 0) == 0 && small[0] == 'x', "cfg: a zero-size buffer is left alone");
}

int main(void)
{
    MM_STATE s, r1, r2, r3;
    static const struct {
        unsigned short button;
        const char *name;
    } cancel_buttons[] = {{MM_BTN_B, "B"}, {MM_BTN_X, "X"}, {MM_BTN_START, "START"}, {MM_BTN_BACK, "BACK"}};
    static const struct {
        unsigned short button;
        const char *name;
    } other_buttons[] = {{MM_BTN_A, "A"}, {MM_BTN_Y, "Y"}, {LB, "LB"}, {RB, "RB"}, {DPAD_UP, "D-pad up"}};
    unsigned int i;
    char desc[128];

    printf("Tap-to-sprint filter tests\n");

    /* 1. A tap on L3 starts a sprint that keeps going. */
    setup();
    check(!is_sprinting(read_pad(0, 0, 30000)), "not sprinting before anything is pressed");
    check(is_sprinting(read_pad(10, MM_BTN_L3, 30000)), "pressing L3 starts the sprint");
    check(is_sprinting(read_pad(80, 0, 30000)), "still sprinting after L3 is released");
    check(is_sprinting(read_pad(2000, 0, 30000)), "still sprinting two seconds later");

    /* 2. Letting go of the stick stops the sprint after ReleaseMs. */
    check(is_sprinting(read_pad(2100, 0, 0)), "stick let go: still sprinting at first");
    check(is_sprinting(read_pad(2300, 0, 0)), "stick let go for 200 ms: still sprinting");
    check(!is_sprinting(read_pad(2360, 0, 0)), "stick let go for 260 ms: the sprint stops");
    check(!is_sprinting(read_pad(3000, 0, 30000)), "pushing forward again doesn't restart the sprint by itself");

    /* 3. A second tap on L3 stops the sprint. */
    latch_sprint();
    check(is_sprinting(read_pad(500, MM_BTN_L3, 30000)), "second tap: still sprinting while L3 is down");
    check(!is_sprinting(read_pad(560, 0, 30000)), "second tap: the sprint stops when L3 is released");
    check(!is_sprinting(read_pad(1500, 0, 30000)), "second tap: stays stopped");

    /* 4. Buttons that cancel the sprint. */
    for (i = 0; i < sizeof(cancel_buttons) / sizeof(cancel_buttons[0]); ++i) {
        latch_sprint();
        sprintf(desc, "%s stops the sprint", cancel_buttons[i].name);
        check(!is_sprinting(read_pad(500, cancel_buttons[i].button, 30000)), desc);
        sprintf(desc, "%s: still not sprinting after it's released", cancel_buttons[i].name);
        check(!is_sprinting(read_pad(600, 0, 30000)), desc);
    }
    latch_sprint();
    check(!is_sprinting(read_pad_full(500, ++g_packet, 0, 30000, 255, 0)), "LT (aim) stops the sprint");
    latch_sprint();
    check(!is_sprinting(read_pad_full(500, ++g_packet, 0, 30000, 0, 255)), "RT (fire) stops the sprint");
    latch_sprint();
    check(is_sprinting(read_pad_full(500, ++g_packet, 0, 30000, 20, 20)), "lightly brushing the triggers doesn't stop it");

    /* 5. Buttons that DON'T cancel it. */
    for (i = 0; i < sizeof(other_buttons) / sizeof(other_buttons[0]); ++i) {
        latch_sprint();
        sprintf(desc, "%s doesn't stop the sprint", other_buttons[i].name);
        check(is_sprinting(read_pad(500, other_buttons[i].button, 30000)), desc);
        sprintf(desc, "%s: still sprinting after it's released", other_buttons[i].name);
        check(is_sprinting(read_pad(600, 0, 30000)), desc);
    }

    /* 6. Grace period after the tap to start moving. */
    setup();
    read_pad(0, 0, 0);
    check(is_sprinting(read_pad(10, MM_BTN_L3, 0)), "tap while standing still: sprinting");
    check(is_sprinting(read_pad(60, 0, 0)), "tap while standing still: after release");
    check(is_sprinting(read_pad(400, 0, 0)), "tap while standing still: within the grace period");
    check(is_sprinting(read_pad(450, 0, 30000)), "starts moving within the grace period");
    check(is_sprinting(read_pad(3000, 0, 30000)), "keeps sprinting while moving");
    setup();
    read_pad(0, 0, 0);
    read_pad(10, MM_BTN_L3, 0);
    read_pad(60, 0, 0);
    check(is_sprinting(read_pad(520, 0, 0)), "standing still: grace period over, the release timer starts");
    check(is_sprinting(read_pad(760, 0, 0)), "standing still: 240 ms, still sprinting");
    check(!is_sprinting(read_pad(780, 0, 0)), "standing still: 260 ms, the sprint stops");

    /* 7. Holding L3 for a while = the original game's "hold to sprint". */
    setup();
    read_pad(0, 0, 30000);
    check(is_sprinting(read_pad(10, MM_BTN_L3, 30000)), "holding L3: sprinting");
    check(is_sprinting(read_pad(600, MM_BTN_L3, 30000)), "holding L3: keeps sprinting while held");
    check(!is_sprinting(read_pad(610, 0, 30000)), "L3 held for 600 ms, then released: the sprint stops");
    setup();
    read_pad(0, 0, 30000);
    read_pad(10, MM_BTN_L3, 30000);
    check(is_sprinting(read_pad(200, 0, 30000)), "190 ms tap: keeps sprinting");

    /* 8. Turned off in MandoModerno.ini = the original game. */
    setup();
    g_cfg.sprintWithOneTap = 0;
    read_pad(0, 0, 30000);
    check(is_sprinting(read_pad(10, MM_BTN_L3, 30000)), "turned off: L3 shows as pressed while it's held");
    check(!is_sprinting(read_pad(80, 0, 30000)), "turned off: no sprint after L3 is released");

    /* 9. HoldMs = 0: holding L3 for a long time doesn't stop the sprint. */
    setup();
    g_cfg.holdMs = 0;
    read_pad(0, 0, 30000);
    read_pad(10, MM_BTN_L3, 30000);
    read_pad(1000, MM_BTN_L3, 30000);
    check(is_sprinting(read_pad(1010, 0, 30000)), "HoldMs=0: still sprinting after release");

    /* 10. Everything else passes through untouched. */
    latch_sprint();
    s = read_pad_full(500, ++g_packet, (unsigned short)(MM_BTN_A | RB), 30000, 10, 20);
    check(s.Gamepad.wButtons == (MM_BTN_A | RB | MM_BTN_L3), "buttons: only L3 is added");
    check(s.Gamepad.bLeftTrigger == 10 && s.Gamepad.bRightTrigger == 20, "triggers unchanged");
    check(s.Gamepad.sThumbLX == 1234 && s.Gamepad.sThumbLY == 30000, "left stick unchanged");
    check(s.Gamepad.sThumbRX == -555 && s.Gamepad.sThumbRY == 777, "right stick unchanged");

    /* 11. Packet number: the game has to notice when the filter releases L3. */
    setup();
    read_pad_full(0, 5, 0, 30000, 0, 0);
    read_pad_full(10, 6, MM_BTN_L3, 30000, 0, 0);
    read_pad_full(20, 7, 0, 30000, 0, 0);
    r1 = read_pad_full(600, 8, 0, 0, 0, 0);
    r2 = read_pad_full(900, 8, 0, 0, 0, 0);
    r3 = read_pad_full(950, 8, 0, 0, 0, 0);
    check(is_sprinting(r1) && !is_sprinting(r2), "packet: the filter releases L3 with no physical change");
    check(r2.dwPacketNumber != r1.dwPacketNumber, "packet: changes when the output changes");
    check(r3.dwPacketNumber == r2.dwPacketNumber, "packet: stays the same when nothing changes");

    /* 12. If L3 is already down when the controller connects, it doesn't latch. */
    setup();
    check(is_sprinting(read_pad(0, MM_BTN_L3, 30000)), "first reading with L3 already down: L3 passes through");
    check(!is_sprinting(read_pad(50, 0, 30000)), "first reading with L3 already down: no sprint after release");

    test_options();

    printf("%d checks, %d failures\n", g_checks, g_failures);
    return g_failures ? 1 : 0;
}
