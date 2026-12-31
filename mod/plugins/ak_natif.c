/* Native AK: makes the game show its own icons and its own "Customize" prompt on the AK.
 * The ak_roue.luau script asks, the plugin checks and then writes. Only in the DISPLAY data
 * of the weapon wheel, and only while the wheel is open.
 * No pointer is ever written, no file and no save is touched, nothing is hooked.
 * Requests ("ak_natif" event, text): "m139=1"  byte 0x139 of the wheel
 *                                    "c6.69=1" byte 0x69 of slot 6
 *                                    "s=1"     state of the stock icon (0 empty, 1 removed, 2 attached)
 *                                              then held, even when the game redraws the wheel
 *                                    "i=1"     icon to hold, without writing anything right away
 *                                    "p=1"     keep "Customize" lit on the AK (0: stop keeping it)
 * To remove it: close the game, then delete ak_natif.asi from the plugins folder. */
#include <vise.h>
#include <string.h>
#include <stdlib.h>
#ifdef NATIF_TEST
#include "test_os.h"
#else
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

#define GAME_IMAGE_BASE 0x5649534547424153ull
#define NOTIFY_FIELD 0x635B9DBEC306DF1Dull /* UIEVENTS::_EVENTS_UI_NOTIFY_FIELD_CHANGED */
#define SCREENS_RVA 0x0999ABD8u
#define BINDINGS_RVA 0x09E24948u
#define HEAP_RVA 0x0ABC3C30u
#define SCREEN_WHEEL 0x2C790E9Cu
#define MODEL_WHEEL 0xAAE9639Cu
#define CLASS_WHEEL 0x9010666Bu
#define AK_NAME 0x7690A28Fu
#define STOCK_ICON 0xCBBF4951B739DEFEull
#define MAX_ASK 32

typedef struct { char kind; uint8_t cell; uint16_t off; uint8_t value; } ask_t;
static const vise_host_api_v1 *g_host;
static vise_handle_t g_tick, g_event;
static uint64_t g_base, g_screen;
static ask_t g_ask[MAX_ASK];
static int g_n, g_logs;
static int g_prompt, g_inside, g_pfight;     /* button to hold, value of 0x183 at that time, frames in a row */
static int g_hold = -1, g_fight; /* icon state to hold, frames in a row where the game undid it */

static void say(const char *text)
{
    const vise_str_view_t v = {text, strlen(text)};
    if (g_logs++ < 20)
        g_host->log(g_host->ctx, VISE_LOG_INFO, v);
}

static int peek(uint64_t at, void *out, size_t n)
{
    SIZE_T got = 0;
    if (at < 0x10000u || at > 0x7FFFFFFEFFFFull)
        return 0;
    return ReadProcessMemory(GetCurrentProcess(), (const void *)(uintptr_t)at, out, n, &got) && got == n;
}

static int poke8(uint64_t at, uint8_t v)
{
    SIZE_T got = 0;
    return WriteProcessMemory(GetCurrentProcess(), (void *)(uintptr_t)at, &v, 1, &got) && got == 1;
}

static uint64_t game_base(void)
{
    vise_native_ctx_v1 call;
    memset(&call, 0, sizeof call);
    call.size = (uint32_t)sizeof call;
    if (g_host->invoke_native(g_host->ctx, GAME_IMAGE_BASE, &call) != VISE_OK || call.return_count < 1u)
        return 0;
    return call.returns[0];
}

static void notify(uint64_t field)
{
    vise_native_ctx_v1 call;
    memset(&call, 0, sizeof call);
    call.size = (uint32_t)sizeof call;
    call.arg_count = 1;
    call.args[0] = field;
    g_host->invoke_native(g_host->ctx, NOTIFY_FIELD, &call);
}

static int wheel_open(void)
{
    uint64_t t, rows;
    uint16_t n, i, busy;
    uint32_t key, vis;
    uint8_t state;
    if (!g_screen) {
        if (!peek(g_base + SCREENS_RVA, &t, 8) || !peek(t + 0x20, &rows, 8) || !peek(t + 0x28, &n, 2) || n > 256)
            return 0;
        for (i = 0; i < n; i++)
            if (peek(rows + i * 16u, &key, 4) && key == SCREEN_WHEEL) {
                peek(rows + i * 16u + 8, &g_screen, 8);
                break;
            }
    }
    if (!g_screen || !peek(g_screen + 0x34, &vis, 4) || !peek(g_screen + 0x38, &busy, 2) || !peek(g_screen + 0x3A, &state, 1))
        return 0;
    return state == 2 && busy == 0 && ((vis & 2u) || !(vis & 1u));
}

static uint64_t wheel_model(void)
{
    uint64_t store, binding = 0, heap, table, at, type;
    uint32_t groups, h = MODEL_WHEEL, probe, slot, key, handle, cls, stride;
    uint8_t ctl[16];
    if (!peek(g_base + BINDINGS_RVA, &groups, 4) || !peek(g_base + BINDINGS_RVA + 8, &store, 8) || !groups ||
        groups > 4096 || (groups & (groups - 1)))
        return 0;
    h = (h ^ (h >> 16)) * 0x85EBCA6Bu;
    h = (h ^ (h >> 13)) * 0xC2B2AE35u;
    h ^= h >> 16;
    for (probe = 0; probe < groups && probe < 8 && !binding; probe++) {
        const uint64_t g = store + (uint64_t)(((h >> 7) + probe) & (groups - 1)) * 0x190u;
        int empty = 0;
        if (!peek(g, ctl, 16))
            return 0;
        for (slot = 0; slot < 16; slot++) {
            empty |= ctl[slot] == 0x80;
            if (ctl[slot] == (h & 0x7F) && peek(g + 0x10 + slot * 0x18, &key, 4) && key == MODEL_WHEEL &&
                peek(g + 0x18 + slot * 0x18, &binding, 8))
                break;
        }
        if (empty)
            break;
    }
    if (!binding || !peek(binding + 0x4C0, &handle, 4) || !peek(binding + 0x4C8, &cls, 4) || cls != CLASS_WHEEL ||
        !peek(g_base + HEAP_RVA, &heap, 8) || !peek(heap + (handle & 0xF) * 64u + 0x1590, &table, 8) ||
        !peek(heap + (handle & 0xF) * 64u + 0x159C, &stride, 4) || stride < 8 || stride > 256 ||
        !peek(table + (uint64_t)((handle >> 4) & 0xFFFF) * stride, &at, 8))
        return 0;
    at &= 0x00FFFFFFFFFFFFFFull;
    return peek(at, &type, 8) && peek(type + 0x18, &key, 4) && key == CLASS_WHEEL ? at : 0;
}

/* Do the 8 bytes around it hold an address or a key? Then leave them alone. */
static int plain_flags(uint64_t at)
{
    uint8_t b[4];
    int i;
    if (!peek(at & ~3ull, b, 4))
        return 0;
    for (i = 0; i < 4; i++)
        if (b[i] > 1)
            return 0;
    return 1;
}

static int set8(uint64_t at, uint8_t v)
{
    uint8_t was, back;
    if (!peek(at, &was, 1))
        return 0;
    if (was == v)
        return 1;
    if (!poke8(at, v) || !peek(at, &back, 1) || back != v)
        return 0;
    notify(at);
    return 1;
}

/* Address of the stock icon state: only if the AK is selected and it really is the right place */
static uint64_t stock_state_at(uint64_t model, uint32_t *state)
{
    uint64_t p, q, key;
    uint32_t name;
    int i;
    if (!peek(model + 0x6C, &name, 4) || name != AK_NAME || !peek(model + 0x168, &p, 8))
        return 0;
    for (i = 0; i < 8; i++)
        if (peek(p + 0xA0 + i * 8u, &q, 8) && peek(q + 0x10, &key, 8) && key == STOCK_ICON)
            return peek(q + 8, state, 4) && *state <= 2 ? q + 8 : 0;
    return 0;
}

static int apply(const ask_t *a, uint64_t model)
{
    uint64_t p, q;
    uint32_t state;
    if (a->kind == 'm') {
        uint8_t inside;
        if (!plain_flags(model + a->off) || !set8(model + a->off, a->value))
            return 0;
        if (a->off == 0x139) {
            g_prompt = a->value && peek(model + 0x183, &inside, 1) && inside <= 1;
            g_inside = g_prompt ? inside : 1;
            g_pfight = 0;
        }
        return 1;
    }
    if (a->kind == 'c') {
        uint32_t n = 0;
        if (!peek(model + 0x20, &p, 8) || !peek(p + 8, &q, 8) || !peek(q + 8, &n, 4) || a->cell >= n ||
            !peek(q + 0x28 + a->cell * 8u, &p, 8) || !peek(p + 8, &q, 8))
            return 0;
        return plain_flags(q + a->off) && set8(q + a->off, a->value);
    }
    p = stock_state_at(model, &state);
    if (!p || !set8(p, a->value))
        return 0;
    g_hold = a->value;
    g_fight = 0;
    return 1;
}

/* The game works the icon out again on every key press: put it back at once, before it shows. */
static void hold(uint64_t model)
{
    uint32_t state;
    const uint64_t at = stock_state_at(model, &state);
    if (!at || state == (uint32_t)g_hold) {
        g_fight = 0;
        return;
    }
    if (++g_fight > 120 || !set8(at, (uint8_t)g_hold)) {
        g_hold = -1; /* the game insists: give up rather than fight it */
        say("ak-natif: icone abandonnee");
    }
}

/* The game also turns "Customize" off on every key press and three times on opening: turn it back on within
 * the same frame. Only on the AK, with the wheel shown, and as long as the menu was not opened or closed since. */
static void hold_prompt(uint64_t model)
{
    uint32_t name;
    uint8_t shown, inside, lit;
    if (!peek(model + 0x6C, &name, 4) || name != AK_NAME || !peek(model + 0x118, &shown, 1) || shown != 1 ||
        !peek(model + 0x183, &inside, 1) || inside != g_inside || !peek(model + 0x139, &lit, 1))
        return;
    if (lit == 1) {
        g_pfight = 0;
        return;
    }
    if (++g_pfight > 120 || !plain_flags(model + 0x139) || !set8(model + 0x139, 1)) {
        g_prompt = 0;
        say("ak-natif: bouton abandonne");
    }
}

static void VISE_CALL on_ask(void *user, vise_str_view_t name, vise_str_view_t json)
{
    char text[40], *e;
    size_t i, n = 0;
    ask_t a;
    (void)user, (void)name;
    for (i = 0; i < json.len && n + 1 < sizeof text; i++)
        if (json.data[i] != '"')
            text[n++] = json.data[i];
    text[n] = 0;
    memset(&a, 0, sizeof a);
    a.kind = text[0];
    e = text + 1;
    if (a.kind == 'c') {
        a.cell = (uint8_t)strtoul(e, &e, 10);
        if (a.cell > 7 || *e++ != '.')
            return;
    }
    if (a.kind == 'c' || a.kind == 'm')
        a.off = (uint16_t)strtoul(e, &e, 16);
    if (*e++ != '=' || e[0] < '0' || e[0] > '2' || e[1])
        return;
    a.value = (uint8_t)(e[0] - '0');
    if (a.kind == 'i') {
        g_hold = a.value, g_fight = 0;
        return;
    }
    if (a.kind == 'p' && a.value < 2) {
        g_prompt = a.value, g_inside = 1, g_pfight = 0;
        return;
    }
    if (!((a.kind == 's') || (a.kind == 'm' && a.value < 2 && a.off >= 0x100 && a.off < 0x1C0) ||
          (a.kind == 'c' && a.value < 2 && a.off >= 0x18 && a.off < 0x80)))
        return;
    if (g_n < MAX_ASK)
        g_ask[g_n++] = a;
}

static void VISE_CALL on_tick(void *user, double dt)
{
    uint64_t model;
    int i, bad = 0;
    (void)user, (void)dt;
    if (!g_n && g_hold < 0 && !g_prompt)
        return;
    if (!g_base)
        g_base = game_base();
    model = g_base ? wheel_model() : 0;
    if (model && g_n && wheel_open())
        for (i = 0; i < g_n; i++)
            bad += !apply(&g_ask[i], model);
    g_n = 0;
    if (model && g_hold >= 0)
        hold(model);
    if (model && g_prompt)
        hold_prompt(model);
    if (bad)
        say("ak-natif: demande refusee, donnees differentes de celles attendues");
}

VISE_PLUGIN_ENTRY(const vise_host_api_v1 *host, vise_plugin_info_v1 *info)
{
    const vise_str_view_t name = {"ak_natif", 8};
    if (!vise_host_compatible(host))
        return VISE_ERR_ABI_MISMATCH;
    if (!info || !host->log || !host->register_tick || !host->unregister_tick || !host->invoke_native ||
        !host->subscribe_event || !host->unsubscribe_event)
        return VISE_ERR_INVALID_ARG;
    if (g_host)
        return VISE_ERR_ALREADY_REGISTERED;
    if (host->register_tick(host->ctx, on_tick, NULL, &g_tick) != VISE_OK)
        return VISE_ERR_INTERNAL;
    if (host->subscribe_event(host->ctx, name, on_ask, NULL, &g_event) != VISE_OK) {
        host->unregister_tick(host->ctx, g_tick);
        return VISE_ERR_INTERNAL;
    }
    g_host = host;
    memset(info, 0, sizeof *info);
    info->size = (uint32_t)sizeof *info;
    info->abi_major = VISE_ABI_MAJOR;
    info->abi_minor = VISE_ABI_MINOR;
    info->name.data = "ak-natif", info->name.len = 8;
    info->version.data = "3", info->version.len = 1;
    info->author.data = "S1N4Y", info->author.len = 5;
    say("ak-natif 3: pret");
    return VISE_OK;
}

VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1 *host)
{
    if (!g_host || host != g_host)
        return;
    host->unsubscribe_event(host->ctx, g_event);
    host->unregister_tick(host->ctx, g_tick);
    g_host = NULL;
}
