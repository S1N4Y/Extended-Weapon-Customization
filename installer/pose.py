"""Build in a staging folder, check, then put in place. If anything fails, everything goes back to how it was."""
import os, sys, json, time, shutil, hashlib, subprocess, threading, queue, collections, datetime
import lieux as L

ICI = os.path.dirname(os.path.abspath(__file__)); PROG = os.path.dirname(ICI)
POIDS = dict(vu=.35, gestes=1.4, modeles=.05, textures=3.2, fixe=.2)


class Arret(Exception): pass


class Echec(Exception):
    def __init__(s, genre, fichier='', detail=''): super().__init__(genre, fichier, detail); s.genre, s.fichier, s.detail = genre, fichier, detail


def machine():
    """(workers, threads per worker) depending on the cores and the free memory"""
    n = os.cpu_count() or 2; m = 4000
    if L.WIN:
        import ctypes

        class M(ctypes.Structure): _fields_ = [('l', ctypes.c_ulong), ('charge', ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in ('tot', 'libre', 'pt', 'pl', 'vt', 'vl', 've')]
        s = M(); s.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)); m = s.libre >> 20
    k = max(1, min(6, n // 2, (m - 500) // 800)); return k, max(1, n // k)


def fabrique(jeu, attente, avance, stop, journal):
    """all the mod files, into 'attente'. avance(share, text, remaining); stop() -> true to stop"""
    P = os.path.join(PROG, 'paquets'); T = sorted(os.listdir(P)); taches = collections.deque([('gestes', f) for f in T if f.endswith('.bin')] + [('modeles', f) for f in T if f.endswith('.npz')] + sorted([('textures', f) for f in T if f.endswith('.tex')], key=lambda x: -os.path.getsize(os.path.join(P, x[1]))))
    k, fils = machine(); journal(f'{k} ouvriers, {fils} fils chacun'); n_vu = 10 + 30; total = n_vu * POIDS['vu'] + 20 * POIDS['gestes'] + 84 * POIDS['modeles'] + 84 * POIDS['textures']; fait = 0.; Q = queue.Queue(); O = []; t0 = time.time(); compte = collections.Counter()
    err = open(os.path.join(attente, '..', 'ouvriers.txt'), 'w', encoding='utf-8')

    def lance():
        py = os.path.join(PROG, 'python', 'python.exe') if L.WIN else sys.executable; kw = dict(creationflags=0x08000000 | 0x4000) if L.WIN else {}
        p = subprocess.Popen([py, os.path.join(ICI, 'ouvrier.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True, encoding='utf-8', **kw); i = len(O); O.append(p)

        def lit():
            for l in p.stdout:
                try: Q.put((i, json.loads(l)))
                except ValueError: pass
            Q.put((i, None))
        threading.Thread(target=lit, daemon=True).start(); dit(i, dict(jeu=jeu, attente=attente, fils=fils)); return i

    def dit(i, d):
        try: O[i].stdin.write(json.dumps(d) + '\n'); O[i].stdin.flush()
        except OSError: pass
    actifs = set()
    try:
        avance(0, 'controle', None); i = lance(); dit(i, dict(quoi='controle', paquet='')); actifs.add(i); phase = 1
        while actifs:
            if stop(): raise Arret()
            try: i, r = Q.get(timeout=.2)
            except queue.Empty: continue
            if r is None:
                if i in actifs: raise Echec('ouvrier', '', f'code {O[i].poll()}')
                continue
            if 'erreur' in r: raise Echec(r['erreur'], r['fichier'], r['detail'])
            if 'vu' in r: fait += POIDS['vu']; avance(fait / total, 'controle', None)
            elif 'fait' in r:
                g = 'textures' if '/textures/' in r['fait'] else 'gestes' if r['fait'].endswith('.zcd') else 'modeles'; compte[g] += 1; fait += POIDS[g]; e = time.time() - t1; f = fait - f1; avance(fait / total, 'fabrique', (total - fait) * e / f if f > total * .08 else None)
            elif 'fini' in r:
                if phase == 1:
                    phase = 2; t1, f1 = time.time(), fait; journal(f'jeu controle en {t1 - t0:.0f} s')
                    while len(O) < min(k, len(taches)): actifs.add(lance())
                    for j in sorted(actifs): dit(j, dict(zip(('quoi', 'paquet'), taches.popleft())))
                elif taches: dit(i, dict(zip(('quoi', 'paquet'), taches.popleft())))
                else: actifs.discard(i); O[i].stdin.close()
        journal(f'fabrique en {time.time() - t0:.0f} s : {dict(compte)}')
    finally:
        for p in O:
            if p.poll() is None: p.kill() if actifs else None
            try: p.wait(10)
            except subprocess.TimeoutExpired: p.kill()
        err.close(); x = open(err.name, encoding='utf-8', errors='replace').read(); os.remove(err.name)
        if x.strip(): journal(x[-2000:])


def ecrit_json(p, d):
    t = p + '.tmp'
    with open(t, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno())
    os.replace(t, p)


def vide(d): shutil.rmtree(d, ignore_errors=True)


def annule(launcher, journal=lambda t: None):
    """puts everything back as it was before an interrupted installation or removal. Does nothing if none was in progress."""
    E = os.path.join(launcher, L.ETAT); p = os.path.join(E, 'en_cours.json'); q = L.lit_json(p)
    if q is None:
        if os.path.exists(p): os.remove(p)
        return False
    for f in reversed(q['fichiers']):
        d = os.path.join(launcher, *f['chemin'].split('/')); a = os.path.join(E, 'avant', *f['chemin'].split('/'))
        if os.path.isfile(a): os.makedirs(os.path.dirname(d), exist_ok=True); os.replace(a, d)
        elif not f['existait'] and os.path.isfile(d) and L.empreinte(d) == f['sha']: os.remove(d)
    for x in sorted(q['dossiers'], key=len, reverse=True):
        try: os.rmdir(os.path.join(launcher, *x.split('/')))
        except OSError: pass
    os.remove(p); vide(os.path.join(E, 'avant')); vide(os.path.join(E, 'attente')); journal('remis comme avant'); return True


def garde_remplaces(E, fichiers):
    """files added by hand by the player (without the installer) are not deleted: they go to 'remplaces'"""
    a = os.path.join(E, 'avant')
    for f in fichiers:
        s = os.path.join(a, *f['chemin'].split('/')); d = os.path.join(E, 'remplaces', *f['chemin'].split('/'))
        if os.path.isfile(s) and not os.path.exists(d): os.makedirs(os.path.dirname(d), exist_ok=True); os.replace(s, d)
    vide(a)


def installe(launcher, jeu, catalogue, version, avance, stop, journal, panne=None, articles=None):
    """the whole job. panne: number of the file at which to simulate a failure (tests only)"""
    E = os.path.join(launcher, L.ETAT); A = os.path.join(E, 'attente'); neuf = not os.path.isdir(E); os.makedirs(E, exist_ok=True); pose = False
    try:
        import retrait; retrait.finit(launcher, journal); os.makedirs(E, exist_ok=True)
        if annule(launcher, journal): journal('un travail interrompu a ete annule')
        vide(A); os.makedirs(A); fabrique(jeu, A, lambda p, t, r: avance(p * .95, t, r), stop, journal)
        for rel in catalogue:
            s = os.path.join(PROG, 'mod', *rel.split('/'))
            if not rel.startswith('mods/'): d = os.path.join(A, *rel.split('/')); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(s, d)
        avance(.955, 'verifie', None)
        for rel, c in catalogue.items():
            if L.empreinte(os.path.join(A, *rel.split('/'))) != c['sha']: raise Echec('resultat', rel)
        if stop(): raise Arret()
        o = L.ouverts(launcher, jeu)
        if o: raise Echec('ouvert', ', '.join(o))
        # --- putting in place: the plan is written before the first file is touched
        vrai = L.chemins(launcher); plan = []; dos = []; anc = (L.lit_json(os.path.join(E, 'installe.json')) or {}); af = anc.get('fichiers', {})
        for rel, c in catalogue.items():
            d = vrai(rel); r = os.path.relpath(d, launcher).replace(os.sep, '/'); plan.append(dict(rel=rel, chemin=r, sha=c['sha'], existait=os.path.isfile(d))); x = os.path.dirname(r)
            while x and not os.path.isdir(os.path.join(launcher, *x.split('/'))) and x not in dos: dos.append(x); x = os.path.dirname(x)
        pl = os.path.join(launcher, retrait.LISTE); vue = b''
        if os.path.isfile(pl):
            with open(pl, 'rb') as g: vue = g.read()
        neuve = retrait.complete(vue, articles) if articles else vue; liste = [dict(chemin=retrait.LISTE, sha=hashlib.sha256(neuve).hexdigest(), existait=os.path.isfile(pl))] if neuve != vue else []
        vide(os.path.join(E, 'avant')); pose = True; ecrit_json(os.path.join(E, 'en_cours.json'), dict(version=version, fichiers=plan + liste, dossiers=dos)); F = {}
        for n, f in enumerate(plan):
            if panne == n: raise OSError('panne simulee')
            d = os.path.join(launcher, *f['chemin'].split('/')); os.makedirs(os.path.dirname(d), exist_ok=True); s = os.path.join(A, *f['rel'].split('/'))
            deja = f['existait'] and L.empreinte(d) == f['sha']
            if f['existait'] and not deja: a = os.path.join(E, 'avant', *f['chemin'].split('/')); os.makedirs(os.path.dirname(a), exist_ok=True); os.replace(d, a)
            if not deja: os.replace(s, d)
            F[f['rel']] = dict(chemin=f['chemin'], sha=f['sha'], deja_la=deja and (f['rel'] not in af or bool(af[f['rel']].get('deja_la')))); avance(.96 + .03 * n / len(plan), 'pose', None)
        if panne == 'liste': raise OSError('panne simulee')
        if liste:                                              # VISE's list goes last, without touching the lines of other mods
            if vue or liste[0]['existait']: os.makedirs(os.path.join(E, 'avant'), exist_ok=True); os.replace(pl, os.path.join(E, 'avant', retrait.LISTE))
            with open(pl, 'wb') as g: g.write(neuve); g.flush(); os.fsync(g.fileno())
            if panne == 'apres liste': raise OSError('panne simulee')
        for f in plan + liste:
            if L.empreinte(os.path.join(launcher, *f['chemin'].split('/'))) != f['sha']: raise Echec('resultat', f['chemin'])
        # old files of ours that are no longer used
        for rel, q in af.items():
            p = os.path.join(launcher, *q['chemin'].split('/'))
            if rel not in catalogue and os.path.isfile(p) and L.empreinte(p) == q['sha']: os.remove(p)
        ecrit_json(os.path.join(E, 'installe.json'), dict(schema=1, version=version, date=datetime.datetime.now().isoformat(timespec='seconds'), fichiers=F, dossiers=sorted(set(dos) | set(anc.get('dossiers', []))), articles=list(articles or ())))
        os.remove(os.path.join(E, 'en_cours.json')); pose = False; garde_remplaces(E, [f for f in plan if f['rel'] not in af]); avance(1, 'fini', None); journal(f'{len(F)} fichiers en place et relus')
        return F
    except BaseException as e:
        journal(f'arret : {type(e).__name__} {e}')
        if pose: annule(launcher, journal)
        raise
    finally:
        vide(A)
        if neuf and not os.path.isfile(os.path.join(E, 'installe.json')) and not os.path.isfile(os.path.join(E, 'en_cours.json')): vide(E)
