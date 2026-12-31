"""The bare minimum of Windows needed for a window: no extra module to install."""
import ctypes
from ctypes import wintypes as W
u, g, k, c = (ctypes.WinDLL(x, use_last_error=True) for x in ('user32', 'gdi32', 'kernel32', 'comctl32'))
LR = ctypes.c_ssize_t; PROC = ctypes.WINFUNCTYPE(LR, W.HWND, W.UINT, W.WPARAM, W.LPARAM)


class WNDCLASS(ctypes.Structure): _fields_ = [('style', W.UINT), ('proc', PROC), ('a', ctypes.c_int), ('b', ctypes.c_int), ('inst', W.HINSTANCE), ('icon', W.HICON), ('cur', W.HANDLE), ('fond', W.HBRUSH), ('menu', W.LPCWSTR), ('nom', W.LPCWSTR)]
class PAINT(ctypes.Structure): _fields_ = [('hdc', W.HDC), ('e', W.BOOL), ('r', W.RECT), ('x', W.BOOL), ('y', W.BOOL), ('z', ctypes.c_byte * 32)]
class INITC(ctypes.Structure): _fields_ = [('n', W.DWORD), ('q', W.DWORD)]


def f(lib, nom, res, *args): x = getattr(lib, nom); x.restype = res; x.argtypes = args; return x


DefWindowProc = f(u, 'DefWindowProcW', LR, W.HWND, W.UINT, W.WPARAM, W.LPARAM); RegisterClass = f(u, 'RegisterClassW', W.ATOM, ctypes.POINTER(WNDCLASS))
CreateWindowEx = f(u, 'CreateWindowExW', W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID)
Send = f(u, 'SendMessageW', LR, W.HWND, W.UINT, W.WPARAM, W.LPARAM); GetMessage = f(u, 'GetMessageW', ctypes.c_int, ctypes.POINTER(W.MSG), W.HWND, W.UINT, W.UINT); IsDialogMessage = f(u, 'IsDialogMessageW', W.BOOL, W.HWND, ctypes.POINTER(W.MSG)); Translate = f(u, 'TranslateMessage', W.BOOL, ctypes.POINTER(W.MSG)); Dispatch = f(u, 'DispatchMessageW', LR, ctypes.POINTER(W.MSG))
SetText = f(u, 'SetWindowTextW', W.BOOL, W.HWND, W.LPCWSTR); Enable = f(u, 'EnableWindow', W.BOOL, W.HWND, W.BOOL); Show = f(u, 'ShowWindow', W.BOOL, W.HWND, ctypes.c_int); Inval = f(u, 'InvalidateRect', W.BOOL, W.HWND, ctypes.POINTER(W.RECT), W.BOOL); Destroy = f(u, 'DestroyWindow', W.BOOL, W.HWND); Quit = f(u, 'PostQuitMessage', None, ctypes.c_int)
Timer = f(u, 'SetTimer', ctypes.c_size_t, W.HWND, ctypes.c_size_t, W.UINT, W.LPVOID); Box = f(u, 'MessageBoxW', ctypes.c_int, W.HWND, W.LPCWSTR, W.LPCWSTR, W.UINT); GetDlgCtrlID = f(u, 'GetDlgCtrlID', ctypes.c_int, W.HWND); LoadCursor = f(u, 'LoadCursorW', W.HANDLE, W.HINSTANCE, W.LPVOID); AdjustRect = f(u, 'AdjustWindowRectEx', W.BOOL, ctypes.POINTER(W.RECT), W.DWORD, W.BOOL, W.DWORD); Metric = f(u, 'GetSystemMetrics', ctypes.c_int, ctypes.c_int); Foreground = f(u, 'SetForegroundWindow', W.BOOL, W.HWND); GetFocus = f(u, 'SetFocus', W.HWND, W.HWND)
BeginPaint = f(u, 'BeginPaint', W.HDC, W.HWND, ctypes.POINTER(PAINT)); EndPaint = f(u, 'EndPaint', W.BOOL, W.HWND, ctypes.POINTER(PAINT)); FillRect = f(u, 'FillRect', ctypes.c_int, W.HDC, ctypes.POINTER(W.RECT), W.HBRUSH); DrawText = f(u, 'DrawTextW', ctypes.c_int, W.HDC, W.LPCWSTR, ctypes.c_int, ctypes.POINTER(W.RECT), W.UINT); GetDC = f(u, 'GetDC', W.HDC, W.HWND); ReleaseDC = f(u, 'ReleaseDC', ctypes.c_int, W.HWND, W.HDC)
CreateFont = f(g, 'CreateFontW', W.HFONT, *[ctypes.c_int] * 5, *[W.DWORD] * 8, W.LPCWSTR); Brush = f(g, 'CreateSolidBrush', W.HBRUSH, W.COLORREF); Select = f(g, 'SelectObject', W.HGDIOBJ, W.HDC, W.HGDIOBJ); TextColor = f(g, 'SetTextColor', W.COLORREF, W.HDC, W.COLORREF); BkMode = f(g, 'SetBkMode', ctypes.c_int, W.HDC, ctypes.c_int); DevCaps = f(g, 'GetDeviceCaps', ctypes.c_int, W.HDC, ctypes.c_int)
Module = f(k, 'GetModuleHandleW', W.HMODULE, W.LPCWSTR); InitC = f(c, 'InitCommonControlsEx', W.BOOL, ctypes.POINTER(INITC))


def rgb(h): return (h >> 16) & 255 | h & 0xFF00 | (h & 255) << 16


def echelle():
    """sharp window on high-density screens"""
    try: ctypes.WinDLL('shcore').SetProcessDpiAwareness(1)
    except (OSError, AttributeError): u.SetProcessDPIAware()
    h = GetDC(None); d = DevCaps(h, 88); ReleaseDC(None, h); return max(d, 96) / 96


def langues():
    """the user's languages according to Windows: display first, then region"""
    k.GetUserDefaultUILanguage.restype = W.WORD; o = ['%04x' % k.GetUserDefaultUILanguage()]; n, t = W.ULONG(), W.ULONG(0)
    try:
        if k.GetUserPreferredUILanguages(8, ctypes.byref(n), None, ctypes.byref(t)) and t.value:
            b = ctypes.create_unicode_buffer(t.value)
            if k.GetUserPreferredUILanguages(8, ctypes.byref(n), b, ctypes.byref(t)): o += [x for x in b[:t.value].split('\0') if x]
    except AttributeError: pass
    b = ctypes.create_unicode_buffer(85)
    if k.GetUserDefaultLocaleName(b, 85): o.append(b.value)
    return o


def francais(): return any(x.lower().startswith('fr') or len(x) == 4 and int(x, 16) & 0x3FF == 0x0C for x in langues() if x)


def styles():
    c = INITC(8, 0xFFFF); InitC(ctypes.byref(c))


class GUID(ctypes.Structure): _fields_ = [('a', ctypes.c_uint32), ('b', ctypes.c_uint16), ('c', ctypes.c_uint16), ('d', ctypes.c_ubyte * 8)]


def guid(s):
    import uuid; return GUID.from_buffer_copy(uuid.UUID(s).bytes_le)


def choisit_dossier(fen, titre, depart=None):
    """the usual Windows dialog to pick a folder; None if cancelled"""
    o = ctypes.OleDLL('ole32'); s = ctypes.OleDLL('shell32'); o.CoCreateInstance.argtypes = [ctypes.POINTER(GUID), W.LPVOID, W.DWORD, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)]; o.CoTaskMemFree.argtypes = [W.LPVOID]; o.CoTaskMemFree.restype = None

    def appelle(p, i, *a, types=()): t = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0][i]; return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(t)(p, *a)
    p = ctypes.c_void_p(); o.CoCreateInstance(ctypes.byref(guid('DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7')), None, 1, ctypes.byref(guid('42f85136-db7e-439c-85f1-e4075d135fc8')), ctypes.byref(p))
    try:
        n = W.DWORD(); appelle(p, 10, ctypes.byref(n), types=(ctypes.POINTER(W.DWORD),)); appelle(p, 9, n.value | 0x20 | 0x40 | 0x800, types=(W.DWORD,)); appelle(p, 17, titre, types=(W.LPCWSTR,))
        if depart:
            q = ctypes.c_void_p(); s.SHCreateItemFromParsingName.argtypes = [W.LPCWSTR, W.LPVOID, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)]
            try: s.SHCreateItemFromParsingName(depart, None, ctypes.byref(guid('43826d1e-e718-42ee-bc55-a1e261c37bfe')), ctypes.byref(q)); appelle(p, 12, q, types=(ctypes.c_void_p,)); appelle(q, 2)
            except OSError: pass
        if appelle(p, 3, fen, types=(W.HWND,)) != 0: return None
        r = ctypes.c_void_p()
        if appelle(p, 20, ctypes.byref(r), types=(ctypes.POINTER(ctypes.c_void_p),)) != 0: return None
        t = ctypes.c_void_p(); h = appelle(r, 5, 0x80058000 - (1 << 32), ctypes.byref(t), types=(ctypes.c_long, ctypes.POINTER(ctypes.c_void_p))); x = ctypes.wstring_at(t.value) if h == 0 else None
        if t: o.CoTaskMemFree(t)
        appelle(r, 2); return x
    finally: appelle(p, 2)
