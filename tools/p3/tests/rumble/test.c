/* Rumble, from the game's two libpad calls (src/platform/pad/ps2_pad.c) to what the controller is told (pad_sdl.c, included here with its statics; stubs.c answers
 * for the rest). The controller is an SDL virtual gamepad that records every request, so real SDL does the renewing and the running out. No disc, no window.
 *
 *   rumble        every case; ends through the game's own quit, which must leave the motors standing
 *   rumble exit   the program ends by exit() in the middle of a shake: the motors stand too */
#define P4PC_RUMBLE_MS 1500
#include "../../../../src/platform/pad/pad_sdl.c"

#ifdef _WIN32
#include <io.h>
#define DUP _dup
#define DUP2 _dup2
#else
#include <unistd.h>
#define DUP dup
#define DUP2 dup2
#endif

int32_t func_00511590(int32_t port, int32_t slot, uint8_t *padbuf);
int32_t func_005119e0(int32_t port, int32_t slot, uint8_t *out);
int32_t func_00512070(int32_t port, int32_t slot, int8_t *actuator);
int32_t func_00512138(int32_t port, int32_t slot, void *align);

/* what the controller was told */
typedef struct Pad {
    SDL_JoystickID id;
    int calls;
    int refuse; /* how many more requests it turns down */
    Uint16 low, high;
} Pad;

static int sFailed, sMenu, sActive, sMay = 1, sQuitting;
static Pad sFirst, sSecond, sDumb, sBalky;

#define CHECK(ok, ...)                                                                                                       \
    do {                                                                                                                     \
        if (!(ok)) {                                                                                                         \
            sFailed++;                                                                                                       \
            printf("FAIL line %d: ", __LINE__);                                                                              \
            printf(__VA_ARGS__);                                                                                             \
            printf("\n");                                                                                                    \
        }                                                                                                                    \
    } while (0)
#define TOLD(pad, n, lo, hi)                                                                                                 \
    CHECK((pad).calls == (n) && (pad).low == (lo) && (pad).high == (hi), "told %d times, last %u %u (wanted %d times, %u %u)", \
          (pad).calls, (unsigned)(pad).low, (unsigned)(pad).high, (n), (unsigned)(lo), (unsigned)(hi))

static bool SDLCALL told(void *userdata, Uint16 low, Uint16 high)
{
    Pad *pad = (Pad *)userdata;
    pad->calls++;
    if (pad->refuse > 0) {
        pad->refuse--;
        return SDL_SetError("no");
    }
    pad->low = low;
    pad->high = high;
    return true;
}

static void attach(Pad *pad, int canRumble)
{
    SDL_VirtualJoystickDesc desc;

    SDL_INIT_INTERFACE(&desc);
    desc.type = SDL_JOYSTICK_TYPE_GAMEPAD;
    desc.naxes = SDL_GAMEPAD_AXIS_COUNT;
    desc.nbuttons = SDL_GAMEPAD_BUTTON_COUNT;
    desc.userdata = pad;
    if (canRumble) desc.Rumble = told;
    memset(pad, 0, sizeof *pad);
    pad->id = SDL_AttachVirtualJoystick(&desc);
    CHECK(pad->id != 0, "no virtual pad: %s", SDL_GetError());
}

/* one game frame: the pad is read */
static void frames(int n)
{
    static uint32_t frame;
    uint8_t packet[32];

    while (n-- > 0) {
        frame++;
        memcpy(p4_guest_base + 0x007CE108u, &frame, sizeof frame);
        CHECK(func_005119e0(0, 0, packet) == 32, "no packet");
        SDL_Delay(16);
    }
}

/* the game's SetActDirect: byte 0 the small motor, byte 1 the large one; h_pad.c leaves the other four as they are */
static void game(int small_motor, int large_motor)
{
    int8_t data[6] = { (int8_t)small_motor, (int8_t)large_motor, 0x55, 0x55, 0x55, 0x55 };
    CHECK(func_00512070(0, 0, data) == 1, "SetActDirect refused");
}

static void align(void)
{
    static uint8_t motors[6] = { 0, 1, 0xFF, 0xFF, 0xFF, 0xFF }; /* h_pad.c sActAlign */
    CHECK(func_00512138(0, 0, motors) == 1, "SetActAlign refused");
    frames(3); /* the request takes two frames */
}

static void window(Uint32 type)
{
    SDL_Event e;
    memset(&e, 0, sizeof e);
    e.type = type;
    CHECK(SDL_PushEvent(&e), "no event");
    frames(1);
}

static int menuActive(void) { return sActive; }
static int menuShown(void) { return sMenu; }
static int may(void) { return sMay; }

/* registered before anything rumbles, so it runs after the port's own exit handler */
static void afterQuit(void)
{
    CHECK(sFirst.low == 0 && sFirst.high == 0 && sFirst.calls > 0, "the program ended and the motors run on: %u %u", (unsigned)sFirst.low, (unsigned)sFirst.high);
    CHECK(sQuitting, "the program ended by itself");
    CHECK(sGamepad == NULL, "the program ended with the pad open: a stop still queued in SDL may be lost");
    printf("rumble: %s, %d failed\n", sFailed ? "FAILED" : "ok", sFailed);
    fflush(stdout);
    _exit(sFailed ? 1 : 0);
}

static int saidInLog(const char *path, const char *what)
{
    char line[512];
    int n = 0;
    FILE *f = fopen(path, "r");

    while (f != NULL && fgets(line, sizeof line, f) != NULL) n += strstr(line, what) != NULL;
    if (f != NULL) fclose(f);
    return n;
}

int main(int argc, char **argv)
{
    const int byExit = argc > 1 && strcmp(argv[1], "exit") == 0;
    uint8_t packet[32];
    int8_t early[6] = { 1, 1, 0, 0, 0, 0 };

    p4_guest_base = calloc(1, 0x800000);
    atexit(afterQuit);
    SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, "1");
    SDL_SetHint(SDL_HINT_JOYSTICK_HIDAPI, "0"); /* this test's pads only */
    if (!SDL_Init(SDL_INIT_GAMEPAD)) {
        printf("FAIL SDL_Init: %s\n", SDL_GetError());
        _exit(1);
    }
    loadBindings();
    sInitState = 1; /* what p4pc_pad_sdl_init does beside its window */
    sInputMode = 0;
    attach(&sFirst, 1);
    CHECK(func_00512070(0, 0, early) == 0, "SetActDirect before the port is open");
    CHECK(func_00511590(0, 0, packet) == 1, "no port");
    frames(3);
    CHECK(sGamepad != NULL && SDL_GetGamepadID(sGamepad) == sFirst.id, "the virtual pad was not opened");
    if (sGamepad == NULL) _exit(1);

    /* a start is quiet: a new game, CONTINUE, a restart. The game sets its pad up and sends two standing motors */
    align();
    game(0, 0);
    frames(10);
    CHECK(sFirst.calls == 0, "a quiet start told the pad %d times", sFirst.calls);

    if (byExit) {
        game(150, 150);
        frames(2);
        TOLD(sFirst, 1, 150 * 257, 0);
        sQuitting = 1;
        exit(0);
    }

    /* the numbers: one value on both motors, as the game writes it. 150 is even: the small motor stands */
    game(150, 150);
    TOLD(sFirst, 1, 38550, 0);
    frames(110); /* 1.7 s and more: longer than one request lasts, so it was renewed; the same values go out once */
    TOLD(sFirst, 1, 38550, 0);
    game(255, 255);
    TOLD(sFirst, 2, 65535, 65535);
    game(1, 128);
    TOLD(sFirst, 3, 128 * 257, 65535);
    game(2, 0);
    TOLD(sFirst, 4, 0, 0);
    game(1, 0);
    TOLD(sFirst, 5, 0, 65535);
    game(0, 0);
    TOLD(sFirst, 6, 0, 0);
    frames(10);
    TOLD(sFirst, 6, 0, 0);

    /* a request runs out once SDL is pumped (here by the test itself; the running game's pump is the pad read), and the next read takes it up again */
    game(150, 150);
    for (int i = 0; i < 100; i++) {
        SDL_Delay(20);
        SDL_PumpEvents();
    }
    TOLD(sFirst, 8, 0, 0);
    frames(2);
    TOLD(sFirst, 9, 38550, 0);

    /* the window loses the focus: at once, also while the game does not read its pad */
    {
        SDL_Event e;
        memset(&e, 0, sizeof e);
        e.type = SDL_EVENT_WINDOW_FOCUS_LOST;
        CHECK(SDL_PushEvent(&e), "no event");
        SDL_Delay(4);
        p4_settings_pump();
    }
    TOLD(sFirst, 10, 0, 0);
    frames(10);
    game(255, 255);
    TOLD(sFirst, 10, 0, 0);
    window(SDL_EVENT_WINDOW_FOCUS_GAINED);
    TOLD(sFirst, 11, 65535, 65535);
    /* the app goes to the background and comes back */
    window(SDL_EVENT_WILL_ENTER_BACKGROUND);
    TOLD(sFirst, 12, 0, 0);
    window(SDL_EVENT_DID_ENTER_FOREGROUND);
    TOLD(sFirst, 13, 65535, 65535);

    /* a key is being bound in the settings: quiet */
    p4pc_pad_set_settings_hooks(NULL, menuActive, menuShown, NULL);
    sActive = 1;
    frames(3);
    TOLD(sFirst, 14, 0, 0);
    /* CONFIG's own page is up: the game's Vibration sample is felt there */
    sActive = 0;
    sMenu = 1;
    frames(3);
    TOLD(sFirst, 15, 65535, 65535);
    sMenu = 0;
    frames(3);
    TOLD(sFirst, 15, 65535, 65535);

    /* a program that shares the controller says no, then yes */
    p4pc_pad_set_rumble_gate(may);
    sMay = 0;
    frames(3);
    TOLD(sFirst, 16, 0, 0);
    game(150, 150);
    TOLD(sFirst, 16, 0, 0);
    sMay = 1;
    frames(1);
    TOLD(sFirst, 17, 38550, 0);

    /* the game sets its pad up anew in the middle of a shake */
    align();
    TOLD(sFirst, 18, 0, 0);

    /* unplugged in the middle of a shake, and another plugged in: it takes up what the game holds */
    game(150, 150);
    TOLD(sFirst, 19, 38550, 0);
    CHECK(SDL_DetachVirtualJoystick(sFirst.id), "detach: %s", SDL_GetError());
    frames(5);
    CHECK(sGamepad == NULL, "the unplugged pad is still open");
    game(255, 255);
    attach(&sSecond, 1);
    frames(5);
    TOLD(sSecond, 1, 65535, 65535);

    /* a controller that cannot rumble: named once, whatever the game does */
    {
        const int saved = DUP(2);
        FILE *log = fopen("rumble-log.tmp", "w");

        CHECK(saved >= 0 && log != NULL, "no log file");
        fflush(stderr);
        DUP2(fileno(log), 2);
        CHECK(SDL_DetachVirtualJoystick(sSecond.id), "detach: %s", SDL_GetError());
        frames(5);
        attach(&sDumb, 0);
        frames(20);
        for (int i = 0; i < 5; i++) {
            game(0, 0);
            frames(3);
            game(150, 150);
            frames(10);
        }
        fflush(stderr);
        DUP2(saved, 2);
        fclose(log);
        CHECK(sGamepad != NULL && SDL_GetGamepadID(sGamepad) == sDumb.id, "the pad without motors was not opened");
        CHECK(saidInLog("rumble-log.tmp", "does not rumble") == 1, "said %d times that it cannot", saidInLog("rumble-log.tmp", "does not rumble"));
    }

    /* one that turns a request down is not asked again for every frame of that shake, and is asked for the next one */
    CHECK(SDL_DetachVirtualJoystick(sDumb.id), "detach: %s", SDL_GetError());
    frames(5);
    game(0, 0);
    attach(&sBalky, 1);
    sBalky.refuse = 1;
    frames(5);
    CHECK(sGamepad != NULL && SDL_GetGamepadID(sGamepad) == sBalky.id, "the pad that turns down was not opened");
    game(150, 150);
    frames(20);
    CHECK(sBalky.calls == 1, "asked %d times in one shake", sBalky.calls);
    game(0, 0);
    game(150, 150);
    TOLD(sBalky, 2, 38550, 0);

    /* a controller that turned down and is pulled out: the next one is asked at once. Then the game's quit in the middle of a shake */
    game(0, 0);
    sBalky.refuse = 1;
    game(150, 150);
    CHECK(SDL_DetachVirtualJoystick(sBalky.id), "detach: %s", SDL_GetError());
    frames(5);
    attach(&sFirst, 1);
    frames(5);
    TOLD(sFirst, 1, 38550, 0);
    sQuitting = 1;
    window(SDL_EVENT_QUIT);
    CHECK(0, "the quit did not end the program");
    return 1;
}
