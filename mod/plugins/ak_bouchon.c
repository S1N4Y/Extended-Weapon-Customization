/* AK plug: hands the AK's official "empty stock" (weaponmod_autorifle_assault_stock_null) over to VISE.
 * VISE only agrees to sell parts the game does not know. So the plugin hides the part for the length
 * of one call to VISE::_ITEM_INFO_ADD (4 bytes changed in memory), then puts the original value back.
 * It acts only once, at startup. No game file is changed, nothing is hooked.
 * To remove it: close the game, then delete ak_bouchon.asi from the plugins folder. */
#include <vise.h>
#include <string.h>
#ifdef BOUCHON_TEST
#include "test_os.h"
#else
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

#define MANAGER_RVA 0x0ABB75A0u
#define STRIDE 0x68u
#define ITEM_NULL 0x3A32A110u               /* the AK's empty stock */
#define KIND_NULL 0x01067DD1u
#define ITEM_WOOD 0xA6845D23u               /* wooden stock: template for the menu */
#define ITEM_LAST 0xDA2FC475u               /* modern stock: used as a check */
#define ITEM_INFO_ADD 0x5649534549494144ull /* VISE::_ITEM_INFO_ADD */
#define GAME_IMAGE_BASE 0x5649534547424153ull
#define MAX_TRIES 200

static const vise_host_api_v1 *g_host;
static vise_handle_t g_tick;
static double g_wait;
static int g_tries, g_done;

static void say(const char *text)
{
    const vise_str_view_t v = {text, strlen(text)};
    g_host->log(g_host->ctx, VISE_LOG_INFO, v);
}

static int peek(uint64_t at, void *out, size_t n)
{
    SIZE_T got = 0;
    if (at < 0x10000u || at > 0x7FFFFFFEFFFFull)
        return 0;
    return ReadProcessMemory(GetCurrentProcess(), (const void *)(uintptr_t)at, out, n, &got) && got == n;
}

static int poke(uint64_t at, uint32_t value)
{
    SIZE_T got = 0;
    uint32_t back = 0;
    return WriteProcessMemory(GetCurrentProcess(), (void *)(uintptr_t)at, &value, 4, &got) && got == 4 &&
           peek(at, &back, 4) && back == value;
}

static uint32_t find(uint64_t items, uint32_t n, uint32_t key)
{
    uint32_t lo = 0, hi = n, k;
    while (lo < hi) {
        const uint32_t mid = lo + (hi - lo) / 2u;
        if (!peek(items + (uint64_t)mid * STRIDE, &k, 4))
            return n;
        if (k == key)
            return mid;
        if (k < key)
            lo = mid + 1u;
        else
            hi = mid;
    }
    return n;
}

/* Game address, given by VISE; its functions only exist on version 1.0.2.1 */
static uint64_t game_base(void)
{
    vise_native_ctx_v1 call;
    memset(&call, 0, sizeof call);
    call.size = (uint32_t)sizeof call;
    if (g_host->invoke_native(g_host->ctx, GAME_IMAGE_BASE, &call) != VISE_OK || call.return_count < 1u)
        return 0;
    return call.returns[0];
}

/* 1 = done, 0 = not ready yet, -1 = refused */
static int hand_over(uint64_t base)
{
    uint64_t mgr = 0, items = 0, at;
    uint16_t n = 0;
    uint32_t row[6], next = 0, i, hidden;
    vise_native_ctx_v1 call;
    vise_status_t st;
    int restored;

    if (!peek(base + MANAGER_RVA, &mgr, 8) || !peek(mgr + 0x58u, &items, 8) || !peek(mgr + 0x60u, &n, 2) || n < 1000u)
        return 0;
    if (find(items, n, ITEM_WOOD) == n || find(items, n, ITEM_LAST) == n)
        return 0;
    i = find(items, n, ITEM_NULL);
    if (i == n || i + 1u >= n)
        return -1;
    at = items + (uint64_t)i * STRIDE;
    hidden = ITEM_NULL + 1u; /* the table stays sorted */
    if (!peek(at, row, sizeof row) || row[0] != ITEM_NULL || row[4] != ITEM_NULL || row[5] != KIND_NULL ||
        !peek(at + STRIDE, &next, 4) || next <= hidden)
        return -1;

    memset(&call, 0, sizeof call);
    call.size = (uint32_t)sizeof call;
    call.arg_count = 2;
    call.args[0] = ITEM_NULL;
    call.args[1] = ITEM_WOOD;
    if (!poke(at, hidden)) {
        poke(at, ITEM_NULL);
        return -1;
    }
    st = g_host->invoke_native(g_host->ctx, ITEM_INFO_ADD, &call);
    restored = poke(at, ITEM_NULL);
    if (!restored) {
        say("ak-bouchon: ATTENTION, valeur d'origine non remise, ferme le jeu sans sauvegarder");
        return -1;
    }
    return st == VISE_OK && (int32_t)call.returns[0] == 1 ? 1 : 0;
}

static void VISE_CALL on_tick(void *user, double dt)
{
    uint64_t base;
    int r;
    (void)user;
    if (g_done)
        return;
    g_wait += dt;
    if (g_wait < 1.0)
        return;
    g_wait = 0;
    base = game_base();
    r = base ? hand_over(base) : 0;
    if (r == 1) {
        g_done = 1;
        say("ak-bouchon: crosse vide confiee a VISE, valeur d'origine remise");
    } else if (r < 0) {
        g_done = 1;
        say("ak-bouchon: refuse, le catalogue n'est pas celui attendu, rien n'est change");
    } else if (++g_tries >= MAX_TRIES) {
        g_done = 1;
        say("ak-bouchon: abandon, catalogue introuvable");
    }
}

VISE_PLUGIN_ENTRY(const vise_host_api_v1 *host, vise_plugin_info_v1 *info)
{
    if (!vise_host_compatible(host))
        return VISE_ERR_ABI_MISMATCH;
    if (!info || !host->log || !host->register_tick || !host->unregister_tick || !host->invoke_native)
        return VISE_ERR_INVALID_ARG;
    if (g_host)
        return VISE_ERR_ALREADY_REGISTERED;
    if (host->register_tick(host->ctx, on_tick, NULL, &g_tick) != VISE_OK)
        return VISE_ERR_INTERNAL;
    g_host = host;
    memset(info, 0, sizeof *info);
    info->size = (uint32_t)sizeof *info;
    info->abi_major = VISE_ABI_MAJOR;
    info->abi_minor = VISE_ABI_MINOR;
    info->name.data = "ak-bouchon", info->name.len = 10;
    info->version.data = "1", info->version.len = 1;
    info->author.data = "S1N4Y", info->author.len = 5;
    return VISE_OK;
}

VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1 *host)
{
    if (!g_host || host != g_host)
        return;
    host->unregister_tick(host->ctx, g_tick);
    g_host = NULL;
}
