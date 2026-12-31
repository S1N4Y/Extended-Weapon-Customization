/* Fast memory reads for ak_roue.luau.
 * vise.memory.read asks Windows to describe the whole region around the address before reading: in this game,
 * each read takes about 9 ms. Here the bytes are requested directly: a few millionths of a second.
 * The script sends "ADDRESS,SIZE" in hexadecimal; the answer comes back at once, empty if the address cannot be read.
 * This plugin only reads. It writes nothing and does nothing until it is asked.
 * To remove it: delete ak_lecture.asi. ak_roue.luau then goes back to VISE's own reads. */
#include <vise.h>
#include <string.h>
#ifdef LECT_TEST
#include "lect_os.h"
#else
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

#define MAX_READ 512u

static const vise_host_api_v1 *g_host;
static vise_handle_t g_said;

static int digit(char c)
{
    return c >= '0' && c <= '9' ? c - '0' : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
}

static void VISE_CALL on_read(void *user, vise_str_view_t name, vise_str_view_t json)
{
    static const char HEX[] = "0123456789ABCDEF";
    const vise_str_view_t reply = {"ak_lecture_reponse", 18};
    uint8_t bytes[MAX_READ];
    char text[MAX_READ * 2 + 2];
    vise_str_view_t out;
    uint64_t part[2] = {0, 0};
    size_t i, n = 0, digits = 0;
    int at = 0, good = 1;
    SIZE_T got = 0;
    (void)user, (void)name;
    if (!g_host)
        return;
    for (i = 0; i < json.len && good; i++) {
        const char c = json.data[i];
        if (c == '"')
            continue;
        if (c == ',' && !at && digits) {
            at = 1, digits = 0;
            continue;
        }
        good = digit(c) >= 0 && ++digits <= (at ? 3u : 12u);
        if (good)
            part[at] = part[at] << 4 | (uint64_t)digit(c);
    }
    good = good && at && digits && part[0] >= 0x10000u && part[0] <= 0x7FFFFFFEFFFFull && part[1] && part[1] % 4u == 0 && part[1] <= MAX_READ;
    if (good && ReadProcessMemory(GetCurrentProcess(), (const void *)(uintptr_t)part[0], bytes, (SIZE_T)part[1], &got) &&
        got == part[1])
        n = (size_t)got;
    text[0] = '"';
    for (i = 0; i < n; i++) { /* in 4-byte words, most significant byte first: the script reads 8 digits at a time */
        const uint8_t v = bytes[i ^ 3u];
        text[1 + i * 2] = HEX[v >> 4], text[2 + i * 2] = HEX[v & 15];
    }
    text[1 + n * 2] = '"';
    out.data = text, out.len = n * 2 + 2;
    g_host->emit_event(g_host->ctx, reply, out, 0);
}

VISE_PLUGIN_ENTRY(const vise_host_api_v1 *host, vise_plugin_info_v1 *info)
{
    const vise_str_view_t ask = {"ak_lecture", 10}, hello = {"ak-lecture 1: pret", 18};
    if (!vise_host_compatible(host))
        return VISE_ERR_ABI_MISMATCH;
    if (!info || !host->log || !host->emit_event || !host->subscribe_event || !host->unsubscribe_event)
        return VISE_ERR_INVALID_ARG;
    if (g_host)
        return VISE_ERR_ALREADY_REGISTERED;
    if (host->subscribe_event(host->ctx, ask, on_read, NULL, &g_said) != VISE_OK)
        return VISE_ERR_INTERNAL;
    g_host = host;
    memset(info, 0, sizeof *info);
    info->size = (uint32_t)sizeof *info;
    info->abi_major = VISE_ABI_MAJOR;
    info->abi_minor = VISE_ABI_MINOR;
    info->name.data = "ak-lecture", info->name.len = 10;
    info->version.data = "1", info->version.len = 1;
    info->author.data = "S1N4Y", info->author.len = 5;
    host->log(host->ctx, VISE_LOG_INFO, hello);
    return VISE_OK;
}

VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1 *host)
{
    if (!g_host || host != g_host)
        return;
    host->unsubscribe_event(host->ctx, g_said);
    g_host = NULL;
}
