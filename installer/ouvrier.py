"""A worker: builds the mod files, one package at a time. Gets one JSON line per job, answers with JSON lines.
The result goes to the staging folder; every file is checked against its hash before it is written."""
import sys, os, json, hashlib, ctypes, traceback
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [ICI] + ([os.path.join(os.path.dirname(ICI), 'modules')] if os.name == 'nt' else [])
import numpy as np
import jeu as J

PAQ = os.path.join(os.path.dirname(ICI), 'paquets')
ENTETES = {(1024, 9): ('ffc3ff61130320000000000000000000', [65536, 131072, 524288, 2097152]), (2048, 10): ('ffc7ff71130320000000000000000000', [131072, 262144, 1048576, 4194304])}


class Mauvais(Exception):
    """the built file is not the expected one"""


def bibliotheque():
    b = ctypes.CDLL(os.path.join(ICI, 'compresse.dll' if os.name == 'nt' else 'compresse.so')); b.compresse.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]; b.compresse.restype = None; return b


class Ouvrier:
    def __init__(s, dossier_jeu, attente, fils):
        s.jeu = J.Jeu(dossier_jeu, json.load(open(os.path.join(PAQ, 'adresses.json'), encoding='utf-8'))); s.att = attente; s.fils = fils; s.dll = None

    def pose(s, rel, octets, sha):
        if hashlib.sha256(octets).hexdigest() != sha: raise Mauvais(rel)
        p = os.path.join(s.att, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f: f.write(octets)
        dis(fait=rel)

    def gestes(s, f):
        import refait_gestes as R
        M, a = R.lit_paquet(os.path.join(PAQ, f)); D = {n: s.jeu.dictionnaire(n, h) for n, h in M['jeu']}; r = R.Refait(M, a, D); d = os.path.basename(f)[:-4]
        for m in M['fichiers']: s.pose(f"mods/stream/{d}_rechargement/{m['nom']}.zcd", r.fichier(m), m['sha'])

    def modeles(s, f):
        import refait_haut as R
        z = np.load(os.path.join(PAQ, f)); m = json.loads(z['meta'].tobytes().decode()); lec = R.Lecteur(s.jeu.modele, m['jeu'])
        for c in m['chargeurs']:
            faits = []
            for x in c['fichiers']:
                try: y, n = R.refait_fichier(z, x['pre'], x, lec, faits)
                except R.Refus as e:
                    if str(e).startswith('le fichier refait'): raise Mauvais(x['nom'])
                    raise J.Different(J.DATA, str(e))
                except Exception as e:
                    if type(e).__name__ == 'error': raise J.Different(J.DATA, x['nom'])      # unreadable stream
                    raise
                faits += n; s.pose('mods/stream/' + x['nom'], y, x['sha'])

    def textures(s, f):
        import refait_tex as R, paquet, vise_textures as T
        s.dll = s.dll or bibliotheque(); r, P = paquet.lit(os.path.join(PAQ, f)); A = {}
        for k, v in r['jeu'].items():
            A[k] = s.jeu.texture(k)
            if hashlib.sha256(A[k].tobytes()).hexdigest() != v: raise J.Different(J.TEX, k)
        for im, nom, cle, sha in zip(R.assemble(r, P, A), r['noms'], r['cles'], r['empreintes']):
            im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)]); l = im.shape[1]; n = 9 if l == 1024 else 10; B = []
            for a in R.niveaux(im, n):
                h, w = a.shape[:2]; p = np.ascontiguousarray(np.pad(a, ((0, max(4, h) - h), (0, max(4, w) - w), (0, 0)), mode='edge')); o = np.zeros(p.shape[0] * p.shape[1], np.uint8)
                s.dll.compresse(p.ctypes.data, o.ctypes.data, p.shape[1], p.shape[0], s.fils); B.append(o.tobytes())
            rec, morceaux = ENTETES[l, n]
            s.pose(f'mods/textures/{nom}.dgtex', T.octets_dgtex(action=T.ADD, key=int(cle), record=bytes.fromhex(rec), align=65536, pool_rel='data\\ttdb\\weapons\\ttdb_weapons.ttpf', data=T.Layout(l, 2048, n, 98, 65536).tiled(B), pieces=morceaux), sha)

    def controle(s, f):
        """reads and checks everything that will be needed, without writing anything"""
        import refait_gestes as G, refait_haut as H
        for g in sorted(os.listdir(PAQ)):
            if g.endswith('.bin'):
                for n, h in G.lit_paquet(os.path.join(PAQ, g))[0]['jeu']: s.jeu.dictionnaire(n, h)
                dis(vu=g)
            elif g.endswith('.npz'):
                m = json.loads(np.load(os.path.join(PAQ, g))['meta'].tobytes().decode()); L = H.Lecteur(s.jeu.modele, m['jeu'])
                for n in m['jeu']:
                    try: L(n)
                    except Exception: raise J.Different(J.DATA, n)
                dis(vu=g)
        for n in s.jeu.adr['textures']: s.jeu.texture(n); dis(vu=n)


def dis(**k): print(json.dumps(k), flush=True)


def main():
    if hasattr(sys.stdin, 'reconfigure'): sys.stdin.reconfigure(encoding='utf-8'); sys.stdout.reconfigure(encoding='utf-8')
    c = json.loads(sys.stdin.readline()); o = Ouvrier(c['jeu'], c['attente'], c['fils'])
    for l in sys.stdin:
        q = json.loads(l)
        try: getattr(o, q['quoi'])(q['paquet']); dis(fini=q['paquet'])
        except J.Different as e: dis(erreur='jeu', fichier=e.args[0], detail=str(e.args[1])); return
        except Mauvais as e: dis(erreur='resultat', fichier=e.args[0], detail=''); return
        except OSError as e: dis(erreur='disque', fichier=str(e.filename or ''), detail=str(e)); return
        except MemoryError: dis(erreur='memoire', fichier=q['paquet'], detail=''); return
        except Exception as e: dis(erreur='interne', fichier=q['paquet'], detail=traceback.format_exc()[-1500:]); return


if __name__ == '__main__': main()
