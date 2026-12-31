"""The installer window. Licensed under GPL-3.0-only, see licences/GPL-3.0.txt"""
import sys, os
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ICI); PROG = os.path.dirname(ICI); BASE = os.path.dirname(PROG)
import ctypes, json, queue, threading, time, traceback, datetime, locale
from ctypes import wintypes as W
import win as X, lieux as L, pose as P, retrait as R
from textes import FR, EN

CAT = json.load(open(os.path.join(PROG, 'catalogue.json'), encoding='utf-8')); ESSAI = '--essai' in sys.argv
CLES = ('vise', 'jeu', 'ferme', 'place', 'mods')
NOIR, BLANC, FOND, GRIS, VERT, ROUGE, ORANGE, ENCRE = map(X.rgb, (0x15181D, 0xFFFFFF, 0xF6F7F9, 0x5B6472, 0x1B8A4B, 0xC62828, 0xF28C28, 0x1D232C))
ID = dict(oter=26, combo=10, bl=11, jeu=12, bj=13, barre=14, etat=15, go=16, non=17, re=18, aide=19, langue=20, t1=21, a1=22, t2=23, a2=24, t3=25, marque=40, ligne=50)


def ou_journal():
    for d in (BASE, os.environ.get('TEMP', '.')):
        try: f = open(os.path.join(d, 'journal.txt'), 'a', encoding='utf-8'); return f
        except OSError: pass


class Fenetre:
    def __init__(s):
        s.e = X.echelle(); X.styles(); s.Q = queue.Queue(); s.log = ou_journal(); s.T = FR if X.francais() else EN
        s.L = []; s.choix = -1; s.jeu = None; s.recherche = True; s.r = {}; s.travail = False; s.retrait = False; s.stop = False; s.num = 0; s.message = None; s.coul = {}; s.ferme_apres = False; s.fini = None
        s.note(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S} version {CAT['version']} essai={ESSAI} coeurs={os.cpu_count()} windows={sys.getwindowsversion()[:3]} langues={X.langues()}")
        s.pol = {n: X.CreateFont(-round(t * s.e), 0, 0, 0, g, 0, 0, 0, 1, 0, 0, 5, 0, 'Segoe UI Symbol' if n == 'm' else 'Segoe UI') for n, t, g in (('n', 15, 400), ('g', 16, 600), ('p', 13, 400), ('t', 25, 600), ('m', 17, 700))}
        s.br = {c: X.Brush(c) for c in (NOIR, FOND, ORANGE)}; s.proc = X.PROC(s.message_win); i = X.Module(None)
        w = X.WNDCLASS(3, s.proc, 0, 0, i, None, X.LoadCursor(None, 32512), s.br[FOND], None, 'EWC'); X.RegisterClass(ctypes.byref(w))
        st = 0x00CA0000 | 0x02000000; r = W.RECT(0, 0, s.x(760), s.x(640)); X.AdjustRect(ctypes.byref(r), st, False, 0); l, h = r.right - r.left, r.bottom - r.top
        s.h = X.CreateWindowEx(0, 'EWC', '', st, max(0, (X.Metric(0) - l) // 2), max(0, (X.Metric(1) - h) // 2), l, h, None, None, i, None); s.c = {}
        S, B = 0x50000000, 0x50010000
        for n, cl, x, y, l, h, st, po in (('langue', 'BUTTON', 672, 18, 66, 28, B, 'p'), ('t1', 'STATIC', 24, 104, 700, 22, S, 'g'), ('a1', 'STATIC', 24, 127, 700, 20, S, 'p'), ('combo', 'COMBOBOX', 24, 151, 576, 300, B | 0x200003, 'n'), ('bl', 'BUTTON', 612, 150, 124, 29, B, 'n'),
                                          ('t2', 'STATIC', 24, 198, 700, 22, S, 'g'), ('a2', 'STATIC', 24, 221, 700, 20, S, 'p'), ('jeu', 'EDIT', 24, 245, 576, 28, S | 0x800880, 'n'), ('bj', 'BUTTON', 612, 244, 124, 29, B, 'n'), ('t3', 'STATIC', 24, 292, 500, 22, S, 'g'), ('re', 'BUTTON', 560, 288, 176, 29, B, 'p')):
            s.cree(n, cl, x, y, l, h, st, po)
        for i in range(5): s.cree(f'marque{i}', 'STATIC', 26, 325 + 38 * i, 24, 24, S, 'm', ID['marque'] + i); s.cree(f'ligne{i}', 'STATIC', 54, 327 + 38 * i, 682, 36, S, 'p', ID['ligne'] + i)
        s.cree('barre', 'msctls_progress32', 24, 526, 712, 14, S, 'n'); s.cree('etat', 'STATIC', 24, 547, 712, 38, S, 'n'); s.cree('aide', 'BUTTON', 24, 592, 90, 32, B, 'n'); s.cree('oter', 'BUTTON', 326, 592, 132, 32, B, 'n'); s.cree('go', 'BUTTON', 470, 592, 150, 32, B | 1, 'n'); s.cree('non', 'BUTTON', 632, 592, 104, 32, B, 'n')
        X.Send(s.c['barre'], 0x401, 0, 1000 << 16); s.mots(); X.Timer(s.h, 1, 100, None); X.Show(s.h, 5); X.Foreground(s.h); threading.Thread(target=s.cherche, daemon=True).start()

    def x(s, v): return round(v * s.e)

    def cree(s, n, cl, x, y, l, h, st, po, i=None):
        s.c[n] = w = X.CreateWindowEx(0, cl, '', st, s.x(x), s.x(y), s.x(l), s.x(h), s.h, i or ID[n], X.Module(None), None); X.Send(w, 0x30, s.pol[po], 1)

    def note(s, t):
        if s.log: s.log.write(t.rstrip() + '\n'); s.log.flush()

    # ---------------------------------------------------------------- display
    def texte(s, n, t, coul=None):
        if coul is not None: s.coul[n] = coul
        X.SetText(s.c[n], t); X.Inval(s.c[n], None, True)

    def mots(s):
        T = s.T; X.SetText(s.h, T['titre']); s.texte('langue', 'English' if T is FR else 'Français')
        for n, q in (('t1', 't1'), ('a1', 'a1'), ('t2', 't2'), ('a2', 'a2'), ('t3', 't3'), ('bl', 'parcourir'), ('bj', 'parcourir'), ('re', 'verifier'), ('aide', 'aide'), ('oter', 'oter')): s.texte(n, T[q])
        s.liste(); s.lignes(); X.Inval(s.h, None, True)

    def liste(s):
        c = s.c['combo']; X.Send(c, 0x14B, 0, 0); T = s.T; N = [f'{L.nom_launcher(d)}   -   {d}' for d in s.L] or [T['cherche'] if s.recherche else T['aucun']]
        for n in N: b = ctypes.create_unicode_buffer(n); X.Send(c, 0x143, 0, ctypes.addressof(b))
        X.Send(c, 0x14E, max(0, s.choix), 0); s.texte('jeu', s.jeu or ('...' if s.recherche else T['vide']))

    def m(s, k):
        """the removal wording when uninstalling, otherwise the installation one"""
        return s.T.get(k + '_r', s.T[k]) if s.retrait else s.T[k]

    def phrase(s, k, bon, d):
        T = s.T; cas = d.get('cas') or ('bon' if bon else 'faux')
        return T[f'{k}_{cas}'].format(**d)

    def lignes(s):
        T = s.T; bon = len(s.r) == 5
        for i, k in enumerate(CLES):
            q = s.r.get(k)
            if q is None: s.texte(f'marque{i}', '\u2022', GRIS); s.texte(f'ligne{i}', T['attente'] if s.launcher() else '', GRIS); bon = False
            else: s.texte(f'marque{i}', '\u2713' if q[0] else '\u2717', VERT if q[0] else ROUGE); s.texte(f'ligne{i}', s.phrase(k, *q), ENCRE if q[0] else ROUGE); bon &= q[0]
        s.bon = bon; deja = bool(s.launcher() and R.est_la(s.launcher()))
        if not s.travail:
            s.texte('go', T['reinstaller'] if deja else T['installer']); s.texte('non', T['fermer'])
            if s.fini: s.texte('etat', *s.fini())
            else: s.texte('etat', T['coupure'] if s.launcher() and R.coupe(s.launcher()) else (T['deja'] if deja else T['pret']) if bon else T['deja_seul'] if deja and s.r else T['bloque'] if any(not v[0] for v in s.r.values()) else T['cherche'] if s.recherche else '', ENCRE if bon else GRIS)
        for n in ('combo', 'bl', 'bj', 're'): X.Enable(s.c[n], not s.travail and not (ESSAI and n in ('combo', 'bl')))
        X.Enable(s.c['go'], bon and not s.travail); s.otable = deja and not s.travail and bool(s.r) and s.r.get('ferme', (True,))[0]; X.Enable(s.c['oter'], s.otable)

    def launcher(s): return s.L[s.choix] if 0 <= s.choix < len(s.L) else None

    # ---------------------------------------------------------------- search and checks (off the window thread, so it stays responsive)
    def cherche(s):
        try:
            if ESSAI: s.Q.put(('trouve', faux_launcher()))
            else: L.cherche_launchers(lambda d: s.Q.put(('trouve', d)), lambda: s.travail)
        except Exception: s.Q.put(('note', traceback.format_exc()))
        s.Q.put(('cherche fini',))

    def controle(s, cherche_jeu=True):
        s.num += 1; n = s.num; d = s.launcher(); j = s.jeu; s.r = {}; s.lignes()
        if not d: return

        def f():
            try:
                jeu = j or (L.cherche_jeu(d) if cherche_jeu else None); s.Q.put(('jeu', n, jeu)); r = L.controles(d, jeu, CAT['fichiers']); s.Q.put(('controles', n, {k: (b, q) for k, b, q in r}))
            except Exception: s.Q.put(('note', traceback.format_exc()))
        threading.Thread(target=f, daemon=True).start()

    # ---------------------------------------------------------------- installation
    def lance(s):
        d, j = s.launcher(), s.jeu; s.travail = True; s.retrait = False; s.stop = False; s.fini = None; s.lignes(); s.texte('non', s.T['arreter']); s.note(f'launcher {d}\njeu {j}')

        def f():
            t = time.time()
            try:
                F = P.installe(d, j, CAT['fichiers'], CAT['version'], lambda p, e, r: s.Q.put(('avance', p, e, r)), lambda: s.stop, lambda t: s.Q.put(('note', t)), articles=CAT['articles'])
                if ESSAI: rapport(d, F, time.time() - t)
                s.Q.put(('fin', 'ok', len(F)))
            except P.Arret: s.Q.put(('fin', 'arret', None))
            except P.Echec as e: s.Q.put(('note', str(e.args))); s.Q.put(('fin', 'echec', (e.genre, e.fichier, e.detail)))
            except OSError as e: s.Q.put(('note', traceback.format_exc())); s.Q.put(('fin', 'echec', ('disque', str(e.filename or ''), str(e))))
            except Exception: s.Q.put(('note', traceback.format_exc())); s.Q.put(('fin', 'echec', ('interne', '', '')))
        threading.Thread(target=f, daemon=True).start()

    def retire(s):
        d = s.launcher()
        if not d: return
        T = s.T; reste = R.reste_monte(d, {int(x, 16) for x in CAT['articles']})
        if X.Box(s.h, T['sur'] + (T['sur_reste'] if reste else '') + T['sur_fin'], T['titre'], 0x134) != 6: return      # Yes / No, No by default
        s.travail = s.retrait = True; s.stop = False; s.fini = None; s.lignes(); s.texte('non', T['arreter']); s.note(f'retrait de {d}, chargeurs montes : {reste}'); j = s.jeu

        def f():
            try:
                if ESSAI: import essai_retrait; s.Q.put(('fin', 'ok', essai_retrait.tout(BASE, d, CAT, lambda t: s.Q.put(('note', t)), lambda p, e, r: s.Q.put(('avance', p, e, r))))); return
                s.Q.put(('fin', 'ok', R.retire(d, j, CAT['articles'], lambda p, e, r: s.Q.put(('avance', p, e, r)), lambda: s.stop, lambda t: s.Q.put(('note', t)))))
            except P.Arret: s.Q.put(('fin', 'arret', None))
            except P.Echec as e: s.Q.put(('note', str(e.args))); s.Q.put(('fin', 'echec', (e.genre, e.fichier, e.detail)))
            except OSError as e: s.Q.put(('note', traceback.format_exc())); s.Q.put(('fin', 'echec', ('disque', str(e.filename or ''), str(e))))
            except Exception: s.Q.put(('note', traceback.format_exc())); s.Q.put(('fin', 'echec', ('interne', '', '')))
        threading.Thread(target=f, daemon=True).start()

    def bilan(s, d):
        T = s.T
        if ESSAI: return T['fini_r_essai'].format(n=T['essai_bon' if d['bon'] else 'essai_faux'])
        return T['fini_r_vieux'] if d['ancienne'] else T['fini_r_modif'].format(n=len(d['modifies'])) if d['modifies'] else T['fini_r']

    def tour(s):
        """news from the other threads"""
        av = None
        while True:
            try: m = s.Q.get_nowait()
            except queue.Empty: break
            if m[0] == 'note': s.note(m[1])
            elif m[0] == 'trouve':
                s.L.append(m[1]); s.note(f'trouve {m[1]}')
                if s.choix < 0: s.choix = 0; s.controle()
                s.liste()
            elif m[0] == 'cherche fini': s.recherche = False; s.liste(); s.lignes()
            elif m[0] == 'jeu' and m[1] == s.num: s.jeu = m[2]; s.liste()
            elif m[0] == 'controles' and m[1] == s.num: s.r = m[2]; s.note('controles ' + json.dumps({k: v for k, v in s.r.items()}, ensure_ascii=False)[:1500]); s.lignes()
            elif m[0] == 'avance': av = m
            elif m[0] == 'fin': av = None; s.termine(m[1], m[2])
        if av and s.travail:
            X.Send(s.c['barre'], 0x402, round(av[1] * 1000), 0); T = s.T; t = s.m('stop') if s.stop else T['e_' + av[2]]
            if av[3] and not s.stop: t += '  ' + T['reste'].format(t=T['sec'] if av[3] < 50 else T['min'].format(n=round(av[3] / 60 + .3) or 1))
            if t != s.message: s.message = t; s.texte('etat', t, ENCRE)

    def termine(s, q, d):
        s.travail = False; s.message = None; s.note(f'fin {q} {d}'); X.Send(s.c['barre'], 0x402, 1000 if q == 'ok' else 0, 0)
        if s.ferme_apres: X.Destroy(s.h); return
        s.fini = {'ok': lambda: ((s.bilan(d) if s.retrait else s.T['fini_essai'].format(n=d) if ESSAI else s.T['fini']), VERT), 'arret': lambda: (s.m('arrete'), GRIS), 'echec': lambda: (s.m('echec'), ROUGE)}[q]; s.lignes()
        if q == 'echec':
            c = d[0] if 'x_' + d[0] in s.T else 'autre'; X.Box(s.h, s.T['x_' + c].format(f=d[1], d=d[2]) + s.m('rien'), s.T['titre'], 0x10)
        fini = s.fini; s.controle(); s.fini = fini

    # ---------------------------------------------------------------- Windows
    def commande(s, i, code):
        if i == ID['combo'] and code == 1 and s.L:
            n = X.Send(s.c['combo'], 0x147, 0, 0)
            if n != s.choix: s.choix = n; s.jeu = None; s.fini = None; s.controle()
        elif code: return
        elif i == ID['bl']:
            d = X.choisit_dossier(s.h, s.T['ch_launcher'], s.launcher())
            if d:
                r = L.racine_vise(d) or (d if R.est_la(d) else None)      # uninstalling still works without VISE
                if not r: X.Box(s.h, s.T['pas_vise'], s.T['titre'], 0x30); return
                M = [n for n, q in enumerate(s.L) if L.meme(q, r)]
                if not M: s.L.append(os.path.normpath(r)); M = [len(s.L) - 1]
                s.choix = M[0]; s.jeu = None; s.fini = None; s.liste(); s.controle()
        elif i == ID['bj']:
            d = X.choisit_dossier(s.h, s.T['ch_jeu'], s.jeu)
            if d:
                r = L.dossier_jeu(d)
                if not r: X.Box(s.h, s.T['pas_jeu'], s.T['titre'], 0x30); return
                s.jeu = r; s.fini = None; s.liste(); s.controle(False)
        elif i == ID['re']: s.fini = None; s.controle()
        elif i == ID['langue']: s.T = EN if s.T is FR else FR; s.message = None; s.mots(); s.texte('non', s.T['arreter' if s.travail else 'fermer'])
        elif i == ID['aide']:
            p = os.path.join(BASE, 'LISEZ-MOI.txt' if s.T is FR else 'README.txt')
            if os.path.isfile(p): os.startfile(p)
        elif i == ID['oter']:
            if s.otable: s.retire()
        elif i == ID['go'] or i == 1:
            if s.bon and not s.travail: s.lance()
        elif i == ID['non'] or i == 2:
            if s.travail:
                if not s.stop and X.Box(s.h, s.m('quitter'), s.T['titre'], 0x24) == 6: s.stop = True; s.message = s.m('stop'); s.texte('etat', s.message, GRIS)
            else: X.Destroy(s.h)

    def message_win(s, h, m, w, l):
        try:
            if m == 0x113: s.tour(); return 0
            if m == 0x111: s.commande(w & 0xFFFF, w >> 16 & 0xFFFF); return 0
            if m == 0x138:                                         # text colour
                i = X.GetDlgCtrlID(l); n = f'marque{i - 40}' if 40 <= i < 45 else f'ligne{i - 50}' if 50 <= i < 55 else {v: q for q, v in ID.items()}.get(i); X.BkMode(w, 1); X.TextColor(w, s.coul.get(n, GRIS if n in ('a1', 'a2') else ENCRE)); return s.br[FOND]
            if m == 0x0F:
                p = X.PAINT(); d = X.BeginPaint(h, ctypes.byref(p)); e = s.x
                for r, c in ((W.RECT(0, 0, e(760), e(84)), NOIR), (W.RECT(0, e(84), e(760), e(88)), ORANGE)): X.FillRect(d, ctypes.byref(r), s.br[c])
                X.BkMode(d, 1)
                for t, f, y, c in ((s.T['titre'], 't', 12, BLANC), (s.T['essai'] if ESSAI else s.T['sous'].format(v='0.9'), 'p', 49, ORANGE if ESSAI else X.rgb(0xB8C0CC))): X.Select(d, s.pol[f]); X.TextColor(d, c); r = W.RECT(e(24), e(y), e(660 if f == 't' else 740), e(y + 36)); X.DrawText(d, t, -1, ctypes.byref(r), 0x820)
                X.EndPaint(h, ctypes.byref(p)); return 0
            if m == 0x10:
                if not s.travail: X.Destroy(h)
                elif s.stop or X.Box(h, s.m('quitter'), s.T['titre'], 0x24) == 6: s.stop = True; s.ferme_apres = True
                return 0
            if m == 0x02: X.Quit(0); return 0
        except Exception: s.note(traceback.format_exc())
        return X.DefWindowProc(h, m, w, l)

    def boucle(s):
        m = W.MSG()
        while X.GetMessage(ctypes.byref(m), None, 0, 0) > 0:
            if not X.IsDialogMessage(s.h, ctypes.byref(m)): X.Translate(ctypes.byref(m)); X.Dispatch(ctypes.byref(m))


# -------------------------------------------------------------------- trial run in a separate folder
def faux_launcher():
    d = os.path.join(BASE, 'resultat', 'faux_launcher'); v = os.path.join(d, '.mod_chargeurs')
    if os.path.isdir(v) and not os.path.exists(os.path.join(d, L.ETAT)): os.rename(v, os.path.join(d, L.ETAT))      # former name, first trial
    os.makedirs(os.path.join(d, 'plugins'), exist_ok=True); os.makedirs(os.path.join(d, 'scripts'), exist_ok=True)
    for f, t in [('vise_core.dll', 'fichier vide, pour l essai'), ('vise-bundle.json', '{"version": "0.9.10"}')] + [('plugins/' + m, 'fichier vide, pour l essai') for m in L.MODULES]:
        with open(os.path.join(d, *f.split('/')), 'w') as g: g.write(t)
    return d


def rapport(d, F, duree):
    """read-only comparison with the mod already installed in a real launcher, if there is one"""
    o = [f"Essai du {datetime.datetime.now():%d/%m/%Y a %H:%M}", f'{len(F)} fichiers fabriques et poses en {duree:.0f} s, toutes les empreintes sont bonnes.']; V = []
    L.cherche_launchers(lambda x: V.append(x), duree=15); n = 0
    for v in V:
        if L.meme(v, d) or os.path.normcase(v).startswith(os.path.normcase(BASE)): continue
        c = L.chemins(v); T = [r for r in F if os.path.isfile(c(r))]
        if len(T) < 100: continue
        n += 1; B = [r for r in T if open(c(r), 'rb').read() == open(os.path.join(d, *F[r]['chemin'].split('/')), 'rb').read()]; o.append(f'Compare a {v} : {len(B)} identiques sur {len(F)}, {len(F) - len(T)} absents.'); o += ['   different : ' + r for r in T if r not in B] + ['   absent : ' + r for r in F if r not in T]
    if not n: o.append('Aucun launcher avec le mod installe : pas de comparaison.')
    open(os.path.join(BASE, 'RESULTAT_ESSAI.txt'), 'w', encoding='utf-8').write('\n'.join(o) + '\n')


def main():
    try: ctypes.OleDLL('ole32').CoInitializeEx(None, 2)
    except OSError: pass
    Fenetre().boucle()
