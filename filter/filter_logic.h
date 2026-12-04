/*
 * Mando Moderno / Modern Gamepad mod for Crysis: the "tap L3 to sprint" logic
 * and the parser for the options in MandoModerno.ini.
 *
 * Nothing in here depends on Windows: it takes a controller reading, modifies
 * it and hands it back, so it can be tested without the game (see test_logic.c).
 *
 * Tap-to-aim and tap-to-crouch are not handled by the filter: the game already
 * has options for them (hud_ctrlZoomMode and cl_crouchToggle). The filter just
 * reads them from the .ini and passes them on to the game in a .cfg file
 * (mm_build_cfg).
 *
 * What it does:
 *   - A tap on L3 keeps L3 "pressed" as far as the game can tell (the game
 *     thinks you're still holding it), so you keep sprinting.
 *   - The latch lets go on its own when you tap L3 again, stop pushing the
 *     left stick forward, aim (LT), fire (RT), crouch (B), reload/use (X),
 *     pause (START) or open the menu (BACK).
 *   - If you hold L3 down for a while (HoldMs), letting go of it stops the
 *     sprint, just like in the original game.
 *   - Everything else (sticks, triggers, other buttons) passes through
 *     untouched.
 */
#ifndef FILTER_LOGIC_H
#define FILTER_LOGIC_H

#define MM_BTN_START 0x0010
#define MM_BTN_BACK  0x0020
#define MM_BTN_L3    0x0040
#define MM_BTN_A     0x1000
#define MM_BTN_B     0x2000
#define MM_BTN_X     0x4000
#define MM_BTN_Y     0x8000

#define MM_TRIGGER_THRESHOLD 30 /* same as XINPUT_GAMEPAD_TRIGGER_THRESHOLD */
#define MM_GRACE_MS 500u        /* time allowed after the tap to start moving */

/* Same memory layout as XINPUT_GAMEPAD / XINPUT_STATE. */
typedef struct {
    unsigned short wButtons;
    unsigned char bLeftTrigger;
    unsigned char bRightTrigger;
    short sThumbLX;
    short sThumbLY;
    short sThumbRX;
    short sThumbRY;
} MM_GAMEPAD;

typedef struct {
    unsigned long dwPacketNumber;
    MM_GAMEPAD Gamepad;
} MM_STATE;

typedef char mm_state_size_check[(sizeof(MM_STATE) == 16) ? 1 : -1];

typedef struct {
    int sprintWithOneTap;    /* 1 = on, 0 = original game behavior */
    int aimWithOneTap;       /* LT: 1 = tap, 0 = hold (the game applies it) */
    int crouchWithOneTap;    /* B/Ctrl: 1 = tap, 0 = hold (the game applies it) */
    unsigned int holdMs;     /* holding L3 longer than this means "hold to sprint" (0 = never) */
    int forwardThreshold;    /* how far forward (%) the stick must be pushed to keep sprinting */
    unsigned int releaseMs;  /* ms below the threshold before the sprint stops */
} MM_CONFIG;

typedef struct {
    int initialized;
    int latched;                /* sprint latched on by a tap */
    int latchedOnThisPress;     /* the current L3 press is the one that latched it */
    int stickLow;               /* the stick is below the forward threshold */
    unsigned long long latchedAt;
    unsigned long long stickLowSince;
    unsigned short prevButtons; /* physical buttons from the previous reading */
    unsigned char prevLt;
    unsigned char prevRt;
    unsigned short prevOutput;  /* buttons handed to the game last time */
    unsigned long prevPacket;   /* previous physical packet number */
    unsigned long packetOffset; /* added so the game notices changes made by the filter */
} MM_PAD;

static void mm_reset(MM_PAD *p)
{
    unsigned char *b = (unsigned char *)p;
    unsigned int i;
    for (i = 0; i < sizeof(*p); ++i)
        b[i] = 0;
}

static void mm_default_config(MM_CONFIG *c)
{
    c->sprintWithOneTap = 1;
    c->aimWithOneTap = 1;
    c->crouchWithOneTap = 1;
    c->holdMs = 400;
    c->forwardThreshold = 25;
    c->releaseMs = 250;
}

/* ---------------------------------------------------------------------
 * Options: MandoModerno.ini  ->  MM_CONFIG  ->  cfg file for the game
 * ------------------------------------------------------------------- */

static unsigned int mm_clamp(long v, unsigned int limit)
{
    if (v < 0)
        return 0;
    return (unsigned long)v > limit ? limit : (unsigned int)v;
}

/* Case-insensitive comparison of key[0..len) with the string name. */
static int mm_key_matches(const char *key, unsigned int len, const char *name)
{
    unsigned int i;
    for (i = 0; i < len; ++i) {
        char x = key[i], y = name[i];
        if (!y)
            return 0;
        if (x >= 'A' && x <= 'Z')
            x = (char)(x - 'A' + 'a');
        if (y >= 'A' && y <= 'Z')
            y = (char)(y - 'A' + 'a');
        if (x != y)
            return 0;
    }
    return name[len] == 0;
}

/* Every option has a Spanish name (Mando Moderno edition) and an English one (Modern Gamepad edition). */
static void mm_apply_option(MM_CONFIG *c, const char *key, unsigned int len, long value)
{
    if (mm_key_matches(key, len, "CorrerConUnToque") || mm_key_matches(key, len, "SprintWithOneTap"))
        c->sprintWithOneTap = value != 0;
    else if (mm_key_matches(key, len, "ApuntarConUnToque") || mm_key_matches(key, len, "AimWithOneTap"))
        c->aimWithOneTap = value != 0;
    else if (mm_key_matches(key, len, "AgacharseConUnToque") || mm_key_matches(key, len, "CrouchWithOneTap"))
        c->crouchWithOneTap = value != 0;
    else if (mm_key_matches(key, len, "MantenerMs") || mm_key_matches(key, len, "HoldMs"))
        c->holdMs = mm_clamp(value, 5000);
    else if (mm_key_matches(key, len, "UmbralAvance") || mm_key_matches(key, len, "ForwardThreshold"))
        c->forwardThreshold = (int)mm_clamp(value, 100);
    else if (mm_key_matches(key, len, "SoltarMs") || mm_key_matches(key, len, "ReleaseMs"))
        c->releaseMs = mm_clamp(value, 5000);
}

static int mm_is_blank(char ch)
{
    return ch == ' ' || ch == '\t';
}

/* Parses "Key=value" lines (whole numbers). Skips comments (; #) and [section] headers. */
static void mm_parse_ini_text(MM_CONFIG *c, const char *t, unsigned int n)
{
    unsigned int i = 0;
    if (n >= 3 && (unsigned char)t[0] == 0xEF && (unsigned char)t[1] == 0xBB && (unsigned char)t[2] == 0xBF)
        i = 3; /* UTF-8 BOM */
    while (i < n) {
        unsigned int start = i, end, eq, keyEnd, v;
        long value = 0;
        int negative = 0, hasDigits = 0;

        while (i < n && t[i] != '\n' && t[i] != '\r')
            ++i;
        end = i;
        while (i < n && (t[i] == '\n' || t[i] == '\r'))
            ++i;

        while (start < end && mm_is_blank(t[start]))
            ++start;
        if (start >= end || t[start] == ';' || t[start] == '#' || t[start] == '[')
            continue;
        for (eq = start; eq < end && t[eq] != '='; ++eq)
            ;
        if (eq >= end)
            continue;
        keyEnd = eq;
        while (keyEnd > start && mm_is_blank(t[keyEnd - 1]))
            --keyEnd;
        v = eq + 1;
        while (v < end && mm_is_blank(t[v]))
            ++v;
        if (v < end && t[v] == '-') {
            negative = 1;
            ++v;
        }
        while (v < end && t[v] >= '0' && t[v] <= '9') {
            if (value < 1000000)
                value = value * 10 + (t[v] - '0');
            hasDigits = 1;
            ++v;
        }
        if (hasDigits && keyEnd > start)
            mm_apply_option(c, t + start, keyEnd - start, negative ? -value : value);
    }
}

static void mm_append_text(char *buf, unsigned int cap, unsigned int *len, const char *s)
{
    while (*s && *len + 1 < cap)
        buf[(*len)++] = *s++;
    buf[*len] = 0;
}

/* Builds the config file for the game (the mod's autoexec.cfg runs it) and returns its length.
   hud_ctrlZoomMode: 0 = aiming works like with the mouse (one tap), 1 = aiming stops when LT is released. */
static unsigned int mm_build_cfg(const MM_CONFIG *c, char *buf, unsigned int cap)
{
    unsigned int len = 0;
    if (cap == 0)
        return 0;
    buf[0] = 0;
    /* The first line must contain "MandoModerno": the uninstallers look for it. */
    mm_append_text(buf, cap, &len, "-- Mando Moderno / Modern Gamepad (MandoModerno)\r\n");
    mm_append_text(buf, cap, &len, "-- Options from MandoModerno.ini. Don't edit this file: the controller filter rewrites it every time the game starts.\r\n");
    mm_append_text(buf, cap, &len, c->crouchWithOneTap ? "cl_crouchToggle = 1\r\n" : "cl_crouchToggle = 0\r\n");
    mm_append_text(buf, cap, &len, c->aimWithOneTap ? "hud_ctrlZoomMode = 0\r\n" : "hud_ctrlZoomMode = 1\r\n");
    return len;
}

static void mm_process(MM_PAD *p, MM_STATE *s, unsigned long long now, const MM_CONFIG *cfg)
{
    const unsigned short physical = s->Gamepad.wButtons;
    const unsigned char lt = s->Gamepad.bLeftTrigger;
    const unsigned char rt = s->Gamepad.bRightTrigger;
    unsigned short pressed, released, output;
    int ltPressed, rtPressed;

    if (!p->initialized) {
        /* First reading: use it as the baseline, so nothing counts as a new press. */
        p->initialized = 1;
        p->prevButtons = physical;
        p->prevLt = lt;
        p->prevRt = rt;
        p->prevOutput = physical;
        p->prevPacket = s->dwPacketNumber;
    }

    pressed = (unsigned short)(physical & ~p->prevButtons);
    released = (unsigned short)(~physical & p->prevButtons);
    ltPressed = lt > MM_TRIGGER_THRESHOLD && p->prevLt <= MM_TRIGGER_THRESHOLD;
    rtPressed = rt > MM_TRIGGER_THRESHOLD && p->prevRt <= MM_TRIGGER_THRESHOLD;
    output = physical;

    if (!cfg->sprintWithOneTap) {
        p->latched = 0;
        p->latchedOnThisPress = 0;
    } else {
        if (pressed & MM_BTN_L3) {
            if (p->latched) {
                /* Second tap: stop sprinting (once L3 is released). */
                p->latched = 0;
                p->latchedOnThisPress = 0;
            } else {
                p->latched = 1;
                p->latchedOnThisPress = 1;
                p->latchedAt = now;
                p->stickLow = 0;
            }
        } else if (p->latched &&
                   ((pressed & (MM_BTN_B | MM_BTN_X | MM_BTN_START | MM_BTN_BACK)) || ltPressed || rtPressed)) {
            p->latched = 0;
            p->latchedOnThisPress = 0;
        }

        if (released & MM_BTN_L3) {
            /* If L3 was held down for a good while, the player meant "hold to sprint". */
            if (p->latched && p->latchedOnThisPress && cfg->holdMs > 0 &&
                now - p->latchedAt >= cfg->holdMs)
                p->latched = 0;
            p->latchedOnThisPress = 0;
        }

        /* Stop sprinting once the stick is let go (only while L3 isn't physically held down). */
        if (p->latched && !(physical & MM_BTN_L3)) {
            const long threshold = (long)cfg->forwardThreshold * 32767L / 100L;
            if ((long)s->Gamepad.sThumbLY < threshold) {
                if (now - p->latchedAt >= MM_GRACE_MS) {
                    if (!p->stickLow) {
                        p->stickLow = 1;
                        p->stickLowSince = now;
                    } else if (now - p->stickLowSince >= cfg->releaseMs) {
                        p->latched = 0;
                    }
                }
            } else {
                p->stickLow = 0;
            }
        }

        if (p->latched)
            output = (unsigned short)(output | MM_BTN_L3);
    }

    /* The game may ignore a reading if its packet number hasn't changed, so when
       the filter changes its output without the controller changing, bump it. */
    if (s->dwPacketNumber == p->prevPacket && output != p->prevOutput)
        p->packetOffset++;
    p->prevPacket = s->dwPacketNumber;

    s->dwPacketNumber += p->packetOffset;
    s->Gamepad.wButtons = output;

    p->prevOutput = output;
    p->prevButtons = physical;
    p->prevLt = lt;
    p->prevRt = rt;
}

#endif
