"""Reads the game files, read-only. Every piece is checked against its hash before it is used.
No game file is ever opened with anything but 'rb'."""
import os, json, struct, zlib, hashlib

ANIM, DATA, TEX, EXE = 'anim.rpf', 'data.rpf', os.path.join('data', 'ttdb', 'weapons', 'ttdb_weapons.ttpf'), 'game_scarlett_master.exe'
BESOIN = (ANIM, DATA, TEX, EXE)
VERSION, DATE_EXE, TAILLE_EXE = '1.0.2.1', 0x6AF783D4, 184995840


class Different(Exception):
    """a piece of the game is not the expected one: (file, piece)"""


def lit_pe(chemin):
    """(internal timestamp, size in memory) of a Windows program"""
    with open(chemin, 'rb') as f:
        t = f.read(4096)
    if t[:2] != b'MZ':
        return None
    p = struct.unpack_from('<I', t, 0x3C)[0]
    if p + 0x54 > len(t) or t[p:p + 4] != b'PE\0\0':
        return None
    return struct.unpack_from('<I', t, p + 8)[0], struct.unpack_from('<I', t, p + 24 + 56)[0]


def bonne_version(dossier):
    return lit_pe(os.path.join(dossier, EXE)) == (DATE_EXE, TAILLE_EXE)


class Jeu:
    def __init__(s, dossier, adresses):
        s.dossier = dossier; s.adr = adresses; s.f = {}; s._pool = None; s._im = {}

    def lis(s, fichier, debut, taille):
        if fichier not in s.f:
            s.f[fichier] = open(os.path.join(s.dossier, fichier), 'rb')
        f = s.f[fichier]; f.seek(debut); b = f.read(taille)
        if len(b) != taille:
            raise Different(fichier, 'taille')
        return b

    def ferme(s):
        for f in s.f.values(): f.close()
        s.f = {}

    # -- animations: one or more zlib streams in a row, aligned on 16
    def dictionnaire(s, nom, empreinte):
        a, n = s.adr['gestes'][nom]; n += 64; b = s.lis(ANIM, a, n); o = b''; i = 0      # the size in the index does not count the gaps between two streams
        try:
            while i < n and b[i] == 0x78:
                d = zlib.decompressobj(); o += d.decompress(b[i:]) + d.flush()
                if hashlib.sha256(o).hexdigest() == empreinte: return o
                if not d.eof: break
                i = (n - len(d.unused_data) + 15) & ~15
        except zlib.error:
            pass
        raise Different(ANIM, nom)

    # -- models: addresses are in the packages, refait_haut checks the hashes
    def modele(s, adresse, taille): return s.lis(DATA, adresse, taille)

    # -- textures
    def pool(s):
        if s._pool is None:
            try:
                n = struct.unpack_from('<I', s.lis(TEX, 0, 16), 4)[0]
                if not 1 < n < 1 << 20: raise Different(TEX, 'index')
                lignes = struct.unpack('<%dQ' % n, s.lis(TEX, 16, n * 8)); e = (24 + (n - 1) * 8 + 255) // 256 * 256
                t = s.lis(TEX, e, 16)
                if t[:4] != b'ETPF': raise Different(TEX, 'index')
                c = struct.unpack_from('<I', t, 8)[0]
                if not 0 < c < 1 << 20: raise Different(TEX, 'index')
                l = s.lis(TEX, e + 16, c * 24); s._pool = lignes, l, {k: i for i, k in enumerate(struct.unpack_from('<%dQ' % c, l, c * 16))}
            except struct.error: raise Different(TEX, 'index')
        return s._pool

    def texture(s, nom):
        """image (h, w, 3) of the largest mip level"""
        import numpy as np, vise_textures as T, bc7
        if nom in s._im: return s._im[nom]
        q = s.adr['textures'][nom]; lignes, li, ix = s.pool(); cle = int(q['cle'], 16)
        if cle not in ix: raise Different(TEX, nom)
        r = li[ix[cle] * 16:ix[cle] * 16 + 16]; d = T.descriptor_fields(r)
        if d['format'] != 98 or d['base'] is None: raise Different(TEX, nom)
        L = T.Layout(d['width'], d['height'], d['mips'], d['format'], T.tile_for_mode(d['mode'])); v = L.levels[0]; brut = bytearray(v.region); de = d['base'] + v.offset; a = de + v.region; vu = 0
        for w, x in zip(lignes, lignes[1:]):
            va, ve = ((w >> 30) & 0x3FFFFF) * 4096, ((x >> 30) & 0x3FFFFF) * 4096
            if va >= a or ve <= de: continue
            o, fin, codec, vide = (w & 0x3FFFFFF) * 256, (x & 0x3FFFFFF) * 256, (w >> 26) & 15, w >> 52; z = s.lis(TEX, o, fin - o - vide)
            if codec == 8:
                try: z = zlib.decompressobj().decompress(z)
                except zlib.error: raise Different(TEX, nom)
            elif codec: raise Different(TEX, nom)
            i, j = max(va, de), min(va + len(z), a); brut[i - de:j - de] = z[i - va:j - va]; vu += j - i
        if vu != v.region: raise Different(TEX, nom)
        p = (T.PATTERNS_4K if L.tile == 4096 else T.PATTERNS_64K)[4]; x = np.arange(v.across); y = np.arange(v.down)
        xp = np.array([T._part(p, int(k), True) for k in x]); yp = np.array([T._part(p, int(k), False) for k in y]); ti = (y // L.tile_down)[:, None] * (v.stored_across // L.tile_across) + x // L.tile_across
        b = np.frombuffer(bytes(brut), np.uint8)[(ti * L.tile + (xp[None] | yp[:, None]))[..., None] + np.arange(16)].tobytes()
        im = bc7.decode(b, d['width'], d['height'])[..., :3].copy()
        if hashlib.sha256(im.tobytes()).hexdigest() != q['empreinte']: raise Different(TEX, nom)
        if len(s._im) > 11: s._im.clear()
        s._im[nom] = im; return im
