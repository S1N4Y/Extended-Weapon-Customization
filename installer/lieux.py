"""Find the launchers that have VISE, find the game, and check everything before writing. This file only reads."""
import os, json, re, struct, time, hashlib, ctypes
import jeu as J

VISE_MINI = (0, 9, 10)
MODULES = ('vise-luau.asi', 'vise-vfs.asi', 'vise-textures.asi')
ETAT = '.ewc'                           # our folder inside the launcher
PLACE_MO = 700
WIN = os.name == 'nt'


def meme(a, b): return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def lit_json(p):
    try:
        with open(p, encoding='utf-8-sig') as f: return json.load(f)
    except (OSError, ValueError): return None


# ------------------------------------------------------------------ launcher
def racine_vise(d, fond=3):
    """the folder that contains vise_core.dll: the given one, or one of its subfolders"""
    vus = [(d, 0)]
    while vus:
        x, n = vus.pop(0)
        if os.path.isfile(os.path.join(x, 'vise_core.dll')): return x
        if n < fond:
            try:
                with os.scandir(x) as s: vus += [(e.path, n + 1) for e in s if e.is_dir(follow_symlinks=False) and e.name.lower() not in SANS]
            except OSError: pass
        if len(vus) > 4000: break
    return None


SANS = {'packages', 'microsoft', 'temp', 'npm-cache', 'node_modules', 'pip', 'google', 'mozilla', 'steam', 'steamapps', 'windows', 'windowsapps', '$recycle.bin', 'system volume information', 'programdata', 'cache', '.git', 'mods', 'stream',
        'appdata', 'onedrive', 'package cache', 'nvidia', 'nvidia corporation', 'unity', 'unrealengine', 'discord', 'conda', 'uv', 'pnpm', 'python', 'data', 'pack', 'sauvegardes'}


def ini(d):
    r = dict(plugins_dir='plugins', scripts_dir='scripts', max_scripts=64)
    try:
        for l in open(os.path.join(d, 'vise.ini'), encoding='utf-8-sig', errors='replace'):
            m = re.match(r'\s*(plugins_dir|scripts_dir|max_scripts)\s*=\s*([^;#\r\n]+)', l)
            if m:
                v = m[2].strip().strip('"').replace('\\', '/').strip('/')
                if m[1] == 'max_scripts': r['max_scripts'] = int(v) if v.isdigit() else 64
                elif v and '..' not in v and ':' not in v: r[m[1]] = v
    except OSError: pass
    return r


def version_vise(d):
    v = (lit_json(os.path.join(d, 'vise-bundle.json')) or {}).get('version')
    m = re.match(r'(\d+)\.(\d+)\.(\d+)', str(v or ''))
    return tuple(map(int, m.groups())) if m else None


def nom_launcher(d):
    """a readable name: the launcher's program, otherwise the folder"""
    try: E = [f[:-4] for f in os.listdir(d) if f.lower().endswith('.exe') and not re.search(r'unins|setup|update|crash|report|redist|install', f, re.I)]
    except OSError: E = []
    E.sort(key=lambda x: ('launcher' in x.lower(), len(x))); b = os.path.basename(d.rstrip('\\/'))
    if b.lower() in ('bin', 'engine', 'runtime', 'release'): b = os.path.basename(os.path.dirname(d.rstrip('\\/')))
    n = E[0] if E else b
    return (b or n) if not b or n.lower() == b.lower() else f'{b} ({n})'


def lecteurs():
    if not WIN: return []
    m = ctypes.windll.kernel32.GetLogicalDrives(); return [f'{chr(65 + i)}:\\' for i in range(26) if m >> i & 1 and ctypes.windll.kernel32.GetDriveTypeW(f'{chr(65 + i)}:\\') == 3]


def cherche_launchers(trouve, arret=lambda: False, duree=25):
    """calls trouve(folder) for every launcher that contains VISE"""
    vus = set(); fin = time.time() + duree

    def ajoute(d):
        d = d and racine_vise(d, 1)
        if d and os.path.normcase(os.path.realpath(d)) not in vus: vus.add(os.path.normcase(os.path.realpath(d))); trouve(os.path.normpath(d))

    env = os.environ.get; bases = [b for b in (env('APPDATA'), env('LOCALAPPDATA')) if b]
    for b in bases:                      # launcher settings files, for every launcher that uses the same format
        try: noms = os.listdir(b)
        except OSError: continue
        for n in noms:
            c = lit_json(os.path.join(b, n, 'launcher-config.json')) if os.path.isfile(os.path.join(b, n, 'launcher-config.json')) else None
            p = c.get('paths') if isinstance(c, dict) else None; e = p.get('larpExe') if isinstance(p, dict) else None
            if isinstance(e, str) and e: ajoute(os.path.dirname(e))
    maison = env('USERPROFILE') or ''; R = [(b, 3) for b in bases[1:]] + [(os.path.join(maison, x), 3) for x in ('Desktop', 'Bureau', 'Downloads', 'Documents', 'Games')] + [(d, 3) for d in lecteurs()]
    for r, fond in R:
        L = [(r, 0)]
        while L and time.time() < fin and not arret():
            x, n = L.pop(0)
            try:
                with os.scandir(x) as s: T = list(s)
            except OSError: continue
            if any(e.name.lower() == 'vise_core.dll' for e in T): ajoute(x); continue
            if n < fond: L += [(e.path, n + 1) for e in T if not e.name.startswith(('$', '.')) and e.name.lower() not in SANS and est_dossier(e)]


def est_dossier(e):
    try: return e.is_dir(follow_symlinks=False)
    except OSError: return False


# ------------------------------------------------------------------ game
def dossier_jeu(d):
    """the given folder, its 'game' subfolder, or None"""
    for x in (d, os.path.join(d, 'game')):
        if all(os.path.isfile(os.path.join(x, f)) for f in (J.DATA, J.EXE)): return os.path.normpath(x)
    return None


def cherche_jeu(launcher):
    """based on the chosen launcher first, then on the others"""
    L = []
    if launcher:
        try:                             # VISE writes the game folder in its log, whatever the launcher
            with open(os.path.join(launcher, 'vise.log'), encoding='utf-8', errors='replace') as f: L += re.findall(r'game folder: (.+)', f.read(4 << 20))[-1:]
        except OSError: pass
        L += [os.path.join(launcher, 'game'), os.path.join(os.path.dirname(launcher), 'game'), launcher, os.path.dirname(launcher)]
    C = []
    for b in (os.environ.get('APPDATA'), os.environ.get('LOCALAPPDATA')):
        if b and os.path.isdir(b):
            for n in os.listdir(b):
                p = os.path.join(b, n, 'launcher-config.json'); c = lit_json(p) if os.path.isfile(p) else None; q = c.get('paths') if isinstance(c, dict) else None
                if isinstance(q, dict) and isinstance(q.get('gameDir'), str) and q['gameDir']:
                    e = q.get('larpExe'); a_lui = launcher and isinstance(e, str) and e and meme(os.path.dirname(e), launcher); C.append((not a_lui, q['gameDir']))
    L = [d for f, d in C if not f] + L + [d for f, d in C if f] + [os.environ.get('VISE_GAME_DIR') or '']
    for d in L:
        j = d.strip() and dossier_jeu(d.strip())
        if j: return j
    return None


# ------------------------------------------------------------------ checks
def ouverts(launcher, jeu):
    """names of the launcher or game programs that are still running"""
    if not WIN: return []
    from ctypes import wintypes as W
    k = ctypes.WinDLL('kernel32', use_last_error=True)

    class PE(ctypes.Structure): _fields_ = [('dwSize', W.DWORD), ('cntUsage', W.DWORD), ('pid', W.DWORD), ('heap', ctypes.c_size_t), ('mod', W.DWORD), ('threads', W.DWORD), ('parent', W.DWORD), ('pri', ctypes.c_long), ('flags', W.DWORD), ('nom', W.WCHAR * 260)]
    k.CreateToolhelp32Snapshot.restype = W.HANDLE; k.CreateToolhelp32Snapshot.argtypes = [W.DWORD, W.DWORD]; k.OpenProcess.restype = W.HANDLE; k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]; k.CloseHandle.argtypes = [W.HANDLE]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [W.HANDLE, ctypes.POINTER(PE)]; k.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD)]
    h = k.CreateToolhelp32Snapshot(2, 0); p = PE(); p.dwSize = ctypes.sizeof(PE); ok = k.Process32FirstW(h, ctypes.byref(p)); o = []; moi = os.getpid(); R = [os.path.normcase(os.path.realpath(x)) + os.sep for x in (launcher, jeu) if x]
    while ok:
        if p.nom.lower() == J.EXE: o.append(p.nom)
        elif p.pid not in (0, 4, moi):
            q = k.OpenProcess(0x1000, False, p.pid)
            if q:
                b = ctypes.create_unicode_buffer(1024); n = W.DWORD(1024)
                if k.QueryFullProcessImageNameW(q, 0, b, ctypes.byref(n)) and any(os.path.normcase(b.value).startswith(r) for r in R): o.append(p.nom)
                k.CloseHandle(q)
        ok = k.Process32NextW(h, ctypes.byref(p))
    k.CloseHandle(h); return sorted(set(o))


def place_mo(d):
    import shutil
    try: return shutil.disk_usage(d).free >> 20
    except OSError: return 0


def chemins(launcher):
    """catalogue -> real path: plugins and scripts can have another name in vise.ini"""
    i = ini(launcher)

    def vrai(rel):
        a, b = rel.split('/', 1); return os.path.join(launcher, *{'plugins': i['plugins_dir'], 'scripts': i['scripts_dir']}.get(a, a).split('/'), *b.split('/'))
    return vrai


def empreinte(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def conflits(launcher, catalogue):
    """files of another mod with the same name, or the same texture key. Returns (conflicting paths, bytes of textures from other mods, number of their scripts, number of files from a version of our mod added by hand)."""
    vrai = chemins(launcher); i = ini(launcher); A = {(rel.split('/')[1] if rel.startswith('mods/') else rel.split('/')[0], os.path.basename(rel).lower()): rel for rel in catalogue}; anc = (lit_json(os.path.join(launcher, ETAT, 'installe.json')) or {}).get('fichiers', {}); o = []
    cles = {q['cle'] for q in catalogue.values() if 'cle' in q}; paq = os.path.join(os.path.dirname(os.path.join(launcher, *i['scripts_dir'].split('/'))), 'packages'); R = [('stream', os.path.join(launcher, 'mods', 'stream')), ('textures', os.path.join(launcher, 'mods', 'textures')), ('plugins', os.path.join(launcher, *i['plugins_dir'].split('/'))), ('scripts', os.path.join(launcher, *i['scripts_dir'].split('/')))]
    try: R += [(g, os.path.join(paq, m, g)) for m in os.listdir(paq) if not m.startswith('.') for g in ('stream', 'textures', 'plugins', 'scripts')]
    except OSError: pass
    autres = 0; scripts = 0; vieux = 0
    for genre, d in R:
        for x, D, F in os.walk(d):
            D[:] = [z for z in D if not z.startswith('.') and z.lower() != 'disabled'] if genre in ('stream', 'textures') else []
            for f in F:
                p = os.path.join(x, f); rel = A.get((genre, f.lower())); nous = False
                if rel:
                    c = catalogue[rel]; nous = meme(p, vrai(rel))      # same name AND same place: it is our mod, current or older
                    vieux += nous and rel not in anc and not (os.path.getsize(p) == c['taille'] and empreinte(p) == c['sha'])
                    if not nous: o.append(p); continue
                if genre == 'textures' and f.lower().endswith('.dgtex') and not nous:
                    autres += os.path.getsize(p)
                    with open(p, 'rb') as g: t = g.read(24)
                    if len(t) == 24 and '%016x' % struct.unpack_from('<Q', t, 16)[0] in cles: o.append(p)
                if genre == 'scripts' and f.lower().endswith('.luau') and not nous: scripts += 1
    return o, autres, scripts, vieux


def controles(launcher, jeu, catalogue):
    """list of (key, ok, details). The first 'false' blocks the installation."""
    o = []
    # 1. VISE
    r = launcher and os.path.isfile(os.path.join(launcher, 'vise_core.dll')); v = r and version_vise(launcher)
    if not r: o.append(('vise', False, dict(cas='absent')))
    elif v and v < VISE_MINI: o.append(('vise', False, dict(cas='vieux', v='.'.join(map(str, v)))))
    else:
        d = os.path.join(launcher, *ini(launcher)['plugins_dir'].split('/')); m = [x for x in MODULES if not os.path.isfile(os.path.join(d, x))]
        o.append(('vise', not m, dict(cas='modules', m=', '.join(m)) if m else dict(cas='bon', v='.'.join(map(str, v)) if v else '?')))
    # 2. game
    m = [f for f in J.BESOIN if not jeu or not os.path.isfile(os.path.join(jeu, f))]
    if not jeu: o.append(('jeu', False, dict(cas='absent')))
    elif m: o.append(('jeu', False, dict(cas='manque', f=', '.join(m))))
    else:
        try: b = J.bonne_version(jeu)
        except OSError: b = False
        o.append(('jeu', b, dict(cas='bon' if b else 'version')))
    if not r: return o
    # 3. nothing open
    q = ouverts(launcher, jeu); o.append(('ferme', not q, dict(p=', '.join(q))))
    # 4. free space and write permission
    p = place_mo(launcher); o.append(('place', p >= PLACE_MO, dict(libre=p, faut=PLACE_MO, manque=max(0, PLACE_MO - p))))
    if not os.access(launcher, os.W_OK) or not essai_ecriture(launcher): o[-1] = ('place', False, dict(cas='droit'))
    # 5. other mods
    c, autres, scripts, vieux = conflits(launcher, catalogue); nous = sum(q['taille'] for r2, q in catalogue.items() if r2.startswith('mods/textures/')); ns = sum(r2.startswith('scripts/') for r2 in catalogue)
    if c: o.append(('mods', False, dict(cas='nom', n=len(c), f=c[0], liste=c)))
    elif autres + nous > 2 << 30: o.append(('mods', False, dict(cas='textures', mo=autres >> 20)))
    elif scripts + ns > ini(launcher)['max_scripts']: o.append(('mods', False, dict(cas='scripts', n=scripts, maxi=ini(launcher)['max_scripts'])))
    else: o.append(('mods', True, dict(cas='ancien', n=vieux) if vieux else dict(cas='bon')))
    return o


def essai_ecriture(d):
    p = os.path.join(d, ETAT + '_essai')
    try:
        os.mkdir(p); os.rmdir(p); return True
    except OSError: return os.path.isdir(p)
