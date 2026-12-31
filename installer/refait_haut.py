"""Rebuilds the mod's magazines from the player's own game models (read-only) and one package per weapon.
The package only holds our own work: our points, our links, and small offsets for the points taken from the game.
numpy only. Maths limited to + - * / and square roots: same bytes on every CPU.
usage: refait_haut.py package.npz output_folder     (the game reader is provided by lecteur())"""
import struct,zlib,hashlib,sys,os,json
import numpy as np
SYS,GFX=0x50000000,0x60000000
u16=lambda d,o:struct.unpack_from('<H',d,o)[0]
u32=lambda d,o:struct.unpack_from('<I',d,o)[0]
u64=lambda d,o:struct.unpack_from('<Q',d,o)[0]
class Refus(Exception): pass
# ------------------------------------------------------------------ game format
class Vue:
    """a decompressed model: system part + graphics part; one mesh per level of detail"""
    def __init__(s,S,G):
        s.S=bytes(S); s.G=G; p=lambda o:u64(s.S,o)-SYS; at=p(24); s.niv=[]
        for l in range(4):
            v=u64(s.S,at+80+8*l)
            if not SYS<=v<SYS+len(s.S): continue
            lp=v-SYS
            if u16(s.S,lp+8)!=1: raise Refus('plusieurs modeles par niveau')
            m=p(p(lp))
            if u16(s.S,m+16)!=1: raise Refus('plusieurs maillages par niveau')
            g=p(p(m+8)); q={}; q['g']=g; vb=q['vba']=p(g+8); f=q['f']=p(vb+64); de=q['desc']=p(g+64); ib=q['iba']=p(de)
            q['vb']=u64(s.S,vb+24)-GFX; q['vn']=u32(s.S,vb+8)*4; q['ib']=u64(s.S,ib+24)-GFX; q['in']=u32(s.S,ib+8)*4; q['n']=u32(s.S,f+0x138)>>10
            q['cases']=[(k,u32(s.S,f+4*k),s.S[f+0xD0+k]) for k in range(52) if s.S[f+0xD0+k]]; s.niv.append(q)
def lit_niveau(v,l):
    """vertex slots (n,size) and triangles of one level"""
    q=v.niv[l]; G=v.G; n=q['n']; V=np.frombuffer(G,np.uint8,q['vn'],q['vb']); C={k:V[o:o+n*z].reshape(n,z) for k,o,z in q['cases']}
    I=bytes(G[q['ib']:q['ib']+q['in']]); a,nt,nr=struct.unpack_from('<3I',I,0); nc=a&(0xFFFF if a&0x40000000 else 0x7FFFFFFF); t=np.frombuffer(I,'<u4',4*nc,12).reshape(nc,4); b=12+16*nc; w=np.frombuffer(I,'<u4',nt,b).astype(np.int64); r=np.frombuffer(I,'<u2',nr,b+4*nt).astype(np.int64)
    d=np.r_[0,np.cumsum((t[:,0].astype(np.int64)&127)+1)][:-1]; m=w>>21; T=np.stack([r[d[m]+(w&127)],r[d[m]+(w>>7&127)],r[d[m]+(w>>14&127)]],1)
    return Niveau(C,bytes(V[:128]),T)
def _i2(a): return np.ascontiguousarray(a).view('<i2').reshape(len(a),-1).astype(np.int64)
def _u4(a): return np.ascontiguousarray(a).view('<u4').reshape(-1).astype(np.int64)
class Niveau:
    def __init__(s,C,tete,T):
        s.C=C; s.tete=tete; s.T=T; p=np.ascontiguousarray(C[0]).view('<u8').reshape(-1); s.Q=np.stack([p>>np.uint64(8)&np.uint64(0xFFFFFF),(p>>np.uint64(32)&np.uint64(0xFFFF))<<np.uint64(8)|p&np.uint64(0xFF),p>>np.uint64(48)],1).astype(np.int64)
        s.lo=np.frombuffer(tete,'<f4',3,96).astype(np.float64); s.pa=np.frombuffer(tete,'<f4',3,112).astype(np.float64); s.X=s.Q*s.pa+s.lo          # order in the file: z, x, y
def distincts(a):
    """distinct values, index of each one, count; stable sort only (numpy's quick sort depends on the CPU)"""
    o=np.argsort(a,kind='stable'); b=a[o]; f=np.r_[True,b[1:]!=b[:-1]]; i=np.empty(len(a),np.int64); i[o]=np.cumsum(f)-1; d=np.flatnonzero(f); return b[d],i,np.diff(np.r_[d,len(a)])
def place_(Q): return distincts(Q[:,0]<<40|Q[:,1]<<16|Q[:,2])[1]
Niveau.place=lambda s:place_(s.Q)          # same number for the game vertices that sit at the same place
def paquetQ(Q):
    a,b,c=Q.astype(np.uint64).T; return (a<<np.uint64(8)|b&np.uint64(255)|(b>>np.uint64(8))<<np.uint64(32)|c<<np.uint64(48)).astype('<u8').view(np.uint8).reshape(-1,8)
# ------------------------------------------------------------------ normal + angle (slot 4), as (x,y,z)
def oct_lit(w):
    x=(w&1023)/1023*2-1; y=(w>>10&1023)/1023*2-1; z=1-np.abs(x)-np.abs(y); a=np.where(z<0,(1-np.abs(y))*np.where(x>=0,1.,-1.),x); b=np.where(z<0,(1-np.abs(x))*np.where(y>=0,1.,-1.),y); n=np.stack([a,b,z],1); return n/np.sqrt(n[:,:1]*n[:,:1]+n[:,1:2]*n[:,1:2]+n[:,2:]*n[:,2:])
def oct_ecrit(n):
    n=n/(np.abs(n[:,:1])+np.abs(n[:,1:2])+np.abs(n[:,2:])); x,y=n[:,0],n[:,1]; m=n[:,2]<0; a=np.where(m,(1-np.abs(y))*np.where(x>=0,1.,-1.),x); b=np.where(m,(1-np.abs(x))*np.where(y>=0,1.,-1.),y); q=lambda v:np.clip(np.rint((v*.5+.5)*1023),0,1023).astype(np.int64); return q(a),q(b)
DEM=(4,9,11)          # slots split into 10-bit fields
UV=(28,29,30,31)
def champs(w): return np.stack([w&1023,w>>10&1023,w>>20&1023,w>>30],1)
def rassemble(c): return (c[:,0]&1023|(c[:,1]&1023)<<10|(c[:,2]&1023)<<20|(c[:,3]&3)<<30).astype('<u4').view(np.uint8).reshape(-1,4)
def prevoit(s,src,rep,modes):
    """what the game (or a level already rebuilt) gives for each vertex. s: package table, src: reference levels, rep: transforms"""
    n=len(s['genre']); X=np.zeros((n,3)); F={k:np.zeros((n,4),np.int64) for k in DEM}; U={k:np.zeros((n,2),np.int64) for k in UV}; B={k:np.repeat(modes[k][None],n,0).astype(np.int64) for k in modes if k not in DEM and k not in UV}
    for k in (30,31): U[k][:]=_i2(modes[k][None])[0]
    for i,(g,t) in enumerate(rep):
        m=np.flatnonzero((s['genre']==1)&(s['ref']==i)); L=src[g]
        if len(m):
            j=s['i'][m,0].astype(np.int64); x=L.X[j]; f={k:champs(_u4(L.C[k][j])) for k in DEM}
            if t is not None:          # rotated around y: z,x
                c,q,a,b=t; x=np.stack([c*x[:,0]-q*x[:,1]+a,q*x[:,0]+c*x[:,1]+b,x[:,2]],1); N=oct_lit(_u4(L.C[4][j])); N=np.stack([q*N[:,2]+c*N[:,0],N[:,1],c*N[:,2]-q*N[:,0]],1); f[4][:,0],f[4][:,1]=oct_ecrit(N)
            X[m]=x
            for k in DEM: F[k][m]=f[k]
            for k in UV: U[k][m]=_i2(L.C[k][j])
            for k in B: B[k][m]=L.C[k][j]
        m=np.flatnonzero((s['genre']==2)&(s['ref']==i))
        if len(m):
            tr=L.T[s['i'][m,0].astype(np.int64)]; p=s['p'][m].astype(np.float64); w=np.stack([1-p[:,0]-p[:,1],p[:,0],p[:,1]],1); me=lambda A:A[tr[:,0]]*w[:,:1]+A[tr[:,1]]*w[:,1:2]+A[tr[:,2]]*w[:,2:]; X[m]=me(L.X); N=me(oct_lit(_u4(L.C[4]))); a,b=oct_ecrit(N); F[4][m,0]=a; F[4][m,1]=b; h=tr[np.arange(len(m)),np.argmax(w,1)]
            F[4][m,2:]=champs(_u4(L.C[4][h]))[:,2:]
            for k in (9,11): F[k][m]=champs(_u4(L.C[k][h]))
            for k in UV: U[k][m]=np.rint(me(_i2(L.C[k]).astype(np.float64))).astype(np.int64)
            for k in B: B[k][m]=L.C[k][h]
    for k in (28,29,30):               # the texture island is stored elsewhere: one simple transform per island
        M=s['M%d'%k].astype(np.float64)
        if len(M):
            il=s['ilot'].astype(np.int64); m=np.flatnonzero(il>0); A=M[il[m]-1]; u=U[k][m].astype(np.float64); U[k][m]=np.rint(np.stack([A[:,0]*u[:,0]+A[:,1]*u[:,1]+A[:,2],A[:,3]*u[:,0]+A[:,4]*u[:,1]+A[:,5]],1)).astype(np.int64)
    a=s['angle'].astype(np.int64)
    if len(a): il=s['ilot'].astype(np.int64); m=il>0; F[4][m,2]=(F[4][m,2]+a[il[m]-1])&1023
    return X,F,U,B
def refait_sommets(s,src,rep,modes,tete):
    lo=np.frombuffer(tete,'<f4',3,96).astype(np.float64); pa=np.frombuffer(tete,'<f4',3,112).astype(np.float64); X,F,U,B=prevoit(s,src,rep,modes); C={}
    Q=np.where((s['genre']>0)[:,None],np.rint((X-lo)/pa).astype(np.int64),0)+s['eQ']; C[0]=paquetQ(Q)
    for k in DEM: C[k]=rassemble(F[k]+s['e%d'%k])
    for k in UV: C[k]=(U[k]+s['e%d'%k]&0xFFFF).astype('<u2').view(np.uint8).reshape(-1,4)
    for k in B: C[k]=(B[k]+s['e%d'%k]&255).astype(np.uint8)
    return C
def refait_triangles(s,src,rep):
    """game triangles taken by number, the others by their three vertices"""
    n=len(s['tq']); T=np.zeros((n,3),np.int64); q=s['tq'].astype(np.int64); m=q==0; T[m]=s['tn'].astype(np.int64)
    for i,(g,t) in enumerate(rep):
        m=np.flatnonzero(q==i+1)
        if not len(m): continue
        L=src[g]; k=s['tj'][m].astype(np.int64); tr=L.T[k>>2]; r=(k&3)[:,None]; tr=np.take_along_axis(tr,(np.arange(3)[None]+r)%3,1)
        pl=L.place(); v=np.flatnonzero((s['genre']==1)&(s['ref']==i)); j=pl[s['i'][v,0].astype(np.int64)]; o=np.argsort(j,kind='stable'); jo=j[o]; T[m]=v[o[np.searchsorted(jo,pl[tr].ravel()).reshape(-1,3)+s['tr'][m]]]
    return T
def demi_haut(x):
    h=struct.unpack('<H',struct.pack('<e',min(x,65000.)))[0]; return h+1 if struct.unpack('<e',struct.pack('<H',h))[0]<x else h
def refait_index(T,X,rust):
    """groups of at most 128 vertices and 128 triangles (VISE's method, drawable_write.py); X as (x,y,z)"""
    G=[];r=[];lo={};tr=[]
    for t in T.tolist():
        nv={v for v in t if v not in lo}
        if tr and (len(tr)>=128 or len(r)+len(nv)>128): G.append((r,tr)); r=[];lo={};tr=[]
        for v in t:
            if v not in lo: lo[v]=len(r); r.append(v)
        tr.append((lo[t[0]],lo[t[1]],lo[t[2]]))
    if tr: G.append((r,tr))
    nt=len(T); nr=sum(len(a) for a,_ in G); tb=bytearray(); w=[]; rf=[]; ft=0
    for i,(a,b) in enumerate(G):
        Q=X[a]; q=np.floor((Q.min(0)+Q.max(0))/2*16+2047.5).astype(np.int64); d=Q-(q-2047)/16.; ra=float(np.sqrt((d[:,0]*d[:,0]+d[:,1]*d[:,1]+d[:,2]*d[:,2]).max()))+.06
        tb+=struct.pack('<4I',len(a)-1|len(b)-1<<7|demi_haut(ra)<<16,len(rf)|ft<<16,int(q[0])|int(q[1])<<12,int(q[2])); w+=[x|y<<7|z<<14|i<<21 for x,y,z in b]; rf+=a; ft+=len(b)
    o=bytearray(struct.pack('<3I',0x80000000|len(G),nt,nr)+tb+np.array(w,'<u4').tobytes()+np.array(rf,'<u2').tobytes()); o+=bytes(-len(o)%16)
    for a,x in rust: struct.pack_into('<I',o,int(a),int(x))
    return bytes(o)
# ------------------------------------------------------------------ system part: copies from the game + our bytes
def recolle(base,ops,lit):
    o=bytearray(); a=0
    for n,c,src in ops.tolist(): o+=lit[a:a+n]; a+=n; o+=base[src:src+c]
    return bytes(o)
def tete_base(b,ancien,neuf):
    """the table of vertex starts follows the new positions"""
    V=bytearray(b); d={o:k for k,o,_ in ancien}; n={k:o for k,o,_ in neuf}
    for i in range(0,92,4):
        x=u32(b,i)
        if x and x>>7: struct.pack_into('<I',V,i,n[d[x>>7]]<<7|(x&127))
    return bytes(V)
def modes_de(L): 
    o={}
    for k,A in L.C.items():
        if k in(0,)+DEM: continue
        v,_,c=distincts(np.ascontiguousarray(A).view('<u4').ravel()); o[k]=np.array([v[int(c.argmax())]],'<u4').view(np.uint8)
    return o
def refait_fichier(z,pre,meta,jeu,faits):
    """z: package, pre: array prefix, jeu(name) -> Vue, faits: levels of this magazine already rebuilt"""
    b=jeu(meta['base']); S=recolle(b.S,z[pre+'ops'],z[pre+'lit'].tobytes()); t=u32(S,0) if 0 else None; v=Vue(S,b''); G=bytearray(meta['G']); src=[]
    for g in meta['ref']: src.append(lit_niveau(jeu(g[0]),g[1]) if isinstance(g[0],str) else faits[g[1]])
    out=[]
    for l,q in enumerate(v.niv):
        p='%s%d_'%(pre,l); s={k:z[p+k] for k in CLE}; r=meta['niv'][l]; bq=b.niv[l]; te=bytearray(tete_base(bytes(b.G[bq['vb']:bq['vb']+128]),bq['cases'],q['cases']))
        for i,x in enumerate(z[p+'tete'].tolist()): struct.pack_into('<I',te,96+4*i,x)
        rep=[(a,None if c is None else c) for a,c in r['rep']]; mo=modes_de(lit_niveau(b,l) if r['mode'] is None else src[r['mode']]); C=refait_sommets(s,src,rep,mo,bytes(te)); T=refait_triangles(s,src,rep); L=Niveau(C,bytes(te),T); out.append(L)
        a=q['vb']; G[a:a+128]=te
        for k,o,_ in q['cases']: x=C[k].tobytes(); G[a+o:a+o+len(x)]=x
        I=refait_index(T,L.X[:,[1,2,0]],z[p+'rust']); G[q['ib']:q['ib']+len(I)]=I
    y=struct.pack('<4I',*meta['entete'])+S+bytes(G)
    if hashlib.sha256(y).hexdigest()!=meta['sha']: raise Refus('le fichier refait ne correspond pas : '+meta['nom'])
    return y,out
CLE=['genre','ref','i','p','ilot','M28','M29','M30','angle','eQ','e4','e9','e11','e28','e29','e30','e31','e16','e20','e24','e25','e26','tq','tj','tr','tn']
# ------------------------------------------------------------------ reading the game
class Lecteur:
    """lis(address,n) returns bytes of data.rpf; every model is checked before it is used"""
    def __init__(s,lis,table): s.lis=lis; s.t=table; s.c={}
    def __call__(s,nom):
        if nom not in s.c:
            e=s.t[nom]; L=[]
            for a,n in e['blocs']: L.append(zlib.decompress(s.lis(a,n)))
            S,G=L[0],b''.join(L[1:])
            if hashlib.sha256(S+G).hexdigest()!=e['sha']: raise Refus('modele du jeu different : '+nom)
            s.c[nom]=Vue(S,G)
        return s.c[nom]
def refait_paquet(f,lis,sortie=None):
    z=np.load(f); m=json.loads(z['meta'].tobytes().decode()); jeu=Lecteur(lis,m['jeu']); R={}
    for c in m['chargeurs']:
        faits=[]
        for x in c['fichiers']:
            y,n=refait_fichier(z,x['pre'],x,jeu,faits); faits+=n; R[x['nom']]=y
            if sortie: d=os.path.join(sortie,os.path.dirname(x['nom'])); os.makedirs(d,exist_ok=True); open(os.path.join(sortie,x['nom']),'wb').write(y)
    return R
