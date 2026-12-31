"""Remove the mod: only our own files, back to the state before the installation. Never touches the game or its saves.
1. the plan is written to en_cours.json, then every file is moved to 'avant': everything can still come back (pose.annule).
2. en_cours.json becomes fin.json: the removal is final; what is left (emptying our folders) can be resumed after a power cut."""
import os, re, stat, shutil
import lieux as L, pose as P

LISTE = 'vise_item_preload.txt'         # kept by VISE next to vise_core.dll, shared by all mods: lines 'ITEM MODEL' and 'KIT ITEM', in hexadecimal
MODIF = 'EWC_modified_files'            # files of ours changed by the player: kept here, outside the folders VISE reads


def loin(base, rel): return os.path.join(base, *rel.split('/'))


def a_nous(launcher):
    """the list written at installation, or None if it is missing or damaged"""
    q = L.lit_json(os.path.join(launcher, L.ETAT, 'installe.json')); F = q.get('fichiers') if isinstance(q, dict) else None
    if not isinstance(F, dict) or not F: return None
    for f in F.values():
        c = f.get('chemin') if isinstance(f, dict) else None
        if not isinstance(c, str) or not isinstance(f.get('sha'), str) or not c or c[0] == '/' or re.search(r'[:\\]|(^|/)\.\.?(/|$)', c): return None
    return q


def est_la(launcher): return any(os.path.isfile(os.path.join(launcher, L.ETAT, f)) for f in ('installe.json', 'fin.json'))


def coupe(launcher): return any(os.path.isfile(os.path.join(launcher, L.ETAT, f)) for f in ('en_cours.json', 'fin.json'))


def filtre(octets, codes):
    """VISE's list without our items. The other lines keep their exact bytes. Returns (bytes, removed lines)"""
    o = []; n = 0
    for l in octets.splitlines(keepends=True):
        m = re.fullmatch(rb'\s*(?:KIT[ \t]+([0-9A-Fa-f]{1,8})|([0-9A-Fa-f]{1,8})[ \t]+[0-9A-Fa-f]{1,8})\s*', l)
        if m and int(m[1] or m[2], 16) in codes: n += 1
        else: o.append(l)
    return b''.join(o), n


def complete(octets, articles):
    """VISE's list with our items. Without them, on the first start after a reinstallation, the game would throw away the magazines stored in the save: it reads the save before our scripts run"""
    la = {int(m[1], 16) for m in re.finditer(rb'(?m)^[ \t]*([0-9A-Fa-f]{1,8})[ \t]+[0-9A-Fa-f]{1,8}[ \t\r]*$', octets)}; n = [f'{a} {b}\n'.encode() for a, b in articles.items() if int(a, 16) not in la]
    return octets + (b'\n' if n and octets and not octets.endswith(b'\n') else b'') + b''.join(n)


def notes(launcher, q):
    """the small files VISE keeps for our scripts: <scripts>/.data/<name>.json"""
    o = []
    for rel, f in q['fichiers'].items():
        if rel.startswith('scripts/') and rel.endswith('.luau'):
            d, n = f['chemin'].rsplit('/', 1); r = f'{d}/.data/{n[:-5]}.json'
            if os.path.isfile(loin(launcher, r)): o.append(r)
    return o


def reste_monte(launcher, codes):
    """true if, according to our notes, a weapon may still carry one of our magazines. The notes also mention old weapons: this is only a warning."""
    q = a_nous(launcher)
    for r in notes(launcher, q) if q else []:
        d = L.lit_json(loin(launcher, r))
        if isinstance(d, dict) and any(k.startswith('tambour_') and v in codes for k, v in d.items()): return True
    return False


def remplaces(launcher, q):
    """files of an older version added by hand, kept at installation"""
    R = os.path.join(launcher, L.ETAT, 'remplaces'); return {r for r, f in q['fichiers'].items() if os.path.isfile(loin(R, f['chemin']))}


def efface(p):
    try: os.remove(p)
    except PermissionError: os.chmod(p, stat.S_IWRITE | stat.S_IREAD); os.remove(p)


def vide(d):
    """deletes one of our folders, even if some files are read-only"""
    def force(f, p, e):
        try: os.chmod(p, stat.S_IWRITE | stat.S_IREAD); f(p)
        except OSError: pass
    shutil.rmtree(d, onerror=force)


def finit(launcher, journal=lambda t: None):
    """second step of the removal. Does nothing if there is nothing left to finish; can be run again as many times as needed"""
    E = os.path.join(launcher, L.ETAT); p = os.path.join(E, 'fin.json'); q = L.lit_json(p)
    if q is None: return False
    for r in q['modifies']:
        a = loin(os.path.join(E, 'avant'), r); d = b = loin(os.path.join(launcher, MODIF), r); n = 2
        if not os.path.isfile(a): continue
        while os.path.exists(d): d = f'{b}.{n}'; n += 1
        os.makedirs(os.path.dirname(d), exist_ok=True); os.replace(a, d)
    i = os.path.join(E, 'installe.json')
    if os.path.isfile(i): efface(i)
    for x in ('avant', 'attente', 'remplaces'): vide(os.path.join(E, x))
    for x in sorted(q['vides'], key=len, reverse=True):
        try: os.rmdir(loin(launcher, x))
        except OSError: pass                                   # a file from another mod is still there: the folder stays
    if os.path.isdir(os.path.join(E, 'avant')): journal('des copies n ont pas pu etre effacees, elles le seront au prochain lancement'); return True
    efface(p)
    try: os.rmdir(E)
    except OSError: pass
    return True


def retire(launcher, jeu, articles, avance, stop, journal, panne=None):
    """the whole removal. panne: number of the step at which to simulate a failure (tests only)"""
    E = os.path.join(launcher, L.ETAT); A = os.path.join(E, 'avant'); R = os.path.join(E, 'remplaces')
    o = L.ouverts(launcher, jeu)
    if o: raise P.Echec('ouvert', ', '.join(o))
    c = L.lit_json(os.path.join(E, 'fin.json'))
    if finit(launcher, journal) and c:                         # the removal was already final, only the clean-up was left
        journal('retrait repris et termine'); avance(1, 'fini', None); return c['bilan']
    if P.annule(launcher, journal): journal('un travail interrompu a ete annule')
    q = a_nous(launcher)
    if q is None: raise P.Echec('liste')
    avance(.02, 'r_lit', None); F = q['fichiers']; codes = {int(x, 16) for x in list(articles) + list(q.get('articles', []))}; vrai = L.chemins(launcher); vieux = remplaces(launcher, q); plan = []; absents = 0
    for n, (rel, f) in enumerate(F.items()):
        if stop(): raise P.Arret()
        r = f['chemin']; d = loin(launcher, r)
        if not os.path.isfile(d):                              # folder renamed in vise.ini since the installation
            v = vrai(rel)
            if os.path.isfile(v) and L.empreinte(v) == f['sha']: d = v; r = os.path.relpath(v, launcher).replace(os.sep, '/')
        la = os.path.isfile(d)
        if rel in vieux: plan.append(dict(chemin=f['chemin'], sha=L.empreinte(loin(R, f['chemin'])), existait=os.path.isfile(loin(launcher, f['chemin'])), quoi='rend', change=la and L.empreinte(d) != f['sha']))
        elif vieux and f.get('deja_la'): continue              # it was already there before us, with the older version
        elif la: plan.append(dict(chemin=r, sha=f['sha'], existait=True, quoi='ote', change=L.empreinte(d) != f['sha']))
        else: absents += 1
        avance(.02 + .5 * n / len(F), 'r_lit', None)
    lignes = 0; neuve = b''
    if not vieux:                                              # the older version is back, so its magazines are still in use
        p = os.path.join(launcher, LISTE)
        if os.path.isfile(p):
            with open(p, 'rb') as g: neuve, lignes = filtre(g.read(), codes)
            if lignes: plan.append(dict(chemin=LISTE, sha='', existait=True, quoi='liste', change=False))
        plan += [dict(chemin=r, sha='', existait=True, quoi='note', change=False) for r in notes(launcher, q)]
    dos = []
    for f in plan:
        x = os.path.dirname(f['chemin'])
        while x and not os.path.isdir(loin(launcher, x)) and x not in dos: dos.append(x); x = os.path.dirname(x)
    P.vide(A); pose = True; P.ecrit_json(os.path.join(E, 'en_cours.json'), dict(version=q.get('version'), retrait=True, fichiers=plan, dossiers=dos))
    try:
        for n, f in enumerate(plan):
            if panne == n: raise OSError('panne simulee')
            if stop(): raise P.Arret()
            d = loin(launcher, f['chemin'])
            if f['existait']: a = loin(A, f['chemin']); os.makedirs(os.path.dirname(a), exist_ok=True); os.replace(d, a)
            if f['quoi'] == 'rend': os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(loin(R, f['chemin']), d); shutil.copystat(loin(R, f['chemin']), d)
            if f['quoi'] == 'liste' and neuve.strip():
                with open(d, 'wb') as g: g.write(neuve); g.flush(); os.fsync(g.fileno())
            avance(.55 + .4 * n / len(plan), 'r_ote', None)
        for f in plan:                                         # read again before deciding
            d = loin(launcher, f['chemin'])
            if f['quoi'] == 'rend' and L.empreinte(d) != f['sha'] or f['quoi'] in ('ote', 'note') and os.path.exists(d): raise P.Echec('retrait', f['chemin'])
            if f['quoi'] == 'liste' and (open(d, 'rb').read() if os.path.isfile(d) else b'') != (neuve if neuve.strip() else b''): raise P.Echec('retrait', LISTE)
        if panne == 'fin': raise OSError('panne simulee')
        ch = [f['chemin'] for f in plan if f['change']]; b = dict(ancienne=bool(vieux), retires=sum(f['quoi'] == 'ote' for f in plan), rendus=len(vieux), modifies=ch, absents=absents, lignes=lignes, notes=sum(f['quoi'] == 'note' for f in plan))
        P.ecrit_json(os.path.join(E, 'en_cours.json'), dict(version=q.get('version'), retrait=True, fichiers=plan, dossiers=dos, modifies=ch, vides=sorted(set(q.get('dossiers', [])) | (set() if vieux else {os.path.dirname(f['chemin']) for r, f in F.items() if r.startswith('mods/stream/')} - {'mods/stream'})), bilan=b))      # our stream subfolders, even if created by hand; they only go away when empty
        os.replace(os.path.join(E, 'en_cours.json'), os.path.join(E, 'fin.json')); pose = False
    except BaseException as e:
        journal(f'arret : {type(e).__name__} {e}')
        if pose: P.annule(launcher, journal)
        raise
    if panne == 'apres': raise KeyboardInterrupt('coupure simulee')
    try: finit(launcher, journal)
    except OSError as e: journal(f'le mod est retire, le menage sera fini au prochain lancement : {e}')
    avance(1, 'fini', None); journal(f'retrait : {b}'); return b
