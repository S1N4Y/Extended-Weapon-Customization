"""Rebuilds the mod's animation files from the game files and a package that only holds our own work.
Standalone: numpy and the standard library. Maths deliberately limited to + - * / and square roots: bit-exact on every PC."""
import struct,json,lzma,hashlib,sys,os
import numpy as np
V0=0x50000000; RO,TR=0x98E1750C,0xF791A95F; MT=MR=None; FPS=60
u16=lambda b,o:struct.unpack_from('<H',b,o)[0]; u32=lambda b,o:struct.unpack_from('<I',b,o)[0]; f32=lambda b,o:struct.unpack_from('<f',b,o)[0]
def ptr(b,o):
    v=struct.unpack_from('<Q',b,o)[0]; return v&0x0fffffff if v>>28==5 and v&0x0fffffff<len(b) else None
def joaat(s):
    h=0
    for c in s.lower().encode(): h=(h+c)&0xffffffff; h=(h+(h<<10))&0xffffffff; h^=h>>6
    h=(h+(h<<3))&0xffffffff; h^=h>>11; return (h+(h<<15))&0xffffffff
MT,MR=joaat('moverabsolutetranslation'),joaat('moverabsoluterotation')
# ---------------------------------------------------------------- reproducible sine and arc cosine (fdlibm formulas)
PIO2,PIO2L=1.57079632679489655800e+00,6.12323399573676603587e-17
def acos_(x):
    """x in [0,1]"""
    pS=(1.66666666666666657415e-01,-3.25565818622400915405e-01,2.01212532134862925881e-01,-4.00555345006794114027e-02,7.91534994289814532176e-04,3.47933107596021167570e-05); qS=(-2.40339491173441421878e+00,2.02094576023350569471e+00,-6.88283971605453293030e-01,7.70381505559019352791e-02)
    r=lambda z:z*(pS[0]+z*(pS[1]+z*(pS[2]+z*(pS[3]+z*(pS[4]+z*pS[5])))))/(1.+z*(qS[0]+z*(qS[1]+z*(qS[2]+z*qS[3]))))
    a=PIO2-(x-(PIO2L-x*r(x*x))); z=(1.-x)*.5; s=np.sqrt(z); df=(np.ascontiguousarray(s,np.float64).view(np.int64)&~0xffffffff).view(np.float64); c=(z-df*df)/np.where(s+df>0,s+df,1.); b=2.*(df+(r(z)*s+c)); return np.where(x<.5,a,b)
def sin_(x):
    """x in [0,pi/2]"""
    S=(-1.66666666666666324348e-01,8.33333333332248946124e-03,-1.98412698298579493134e-04,2.75573137070700676789e-06,-2.50507602534068634195e-08,1.58969099521155010221e-10); C=(4.16666666666666019037e-02,-1.38888888888741095749e-03,2.48015872894767294178e-05,-2.75573143513906633035e-07,2.08757232129817482790e-09,-1.13596475577881948265e-11)
    z=x*x; a=x+x*z*(S[0]+z*(S[1]+z*(S[2]+z*(S[3]+z*(S[4]+z*S[5]))))); y=(PIO2-x)+PIO2L; z=y*y; c=1.-(.5*z-z*z*(C[0]+z*(C[1]+z*(C[2]+z*(C[3]+z*(C[4]+z*C[5])))))); return np.where(x<.7853981633974483,a,c)
dot=lambda a,b:((a[:,0]*b[:,0]+a[:,1]*b[:,1])+a[:,2]*b[:,2])+a[:,3]*b[:,3]
norme=lambda q:q/np.sqrt(dot(q,q))[:,None]
def slerp(a,b,u):
    d=dot(a,b); b=np.where(d[:,None]>=0,b,-b); d=np.minimum(np.abs(d),1.); u=np.asarray(u,float); p=d>.9995; th=acos_(np.where(p,0.,d)); st=sin_(th); q=(sin_((1.-u)*th)[:,None]*a+sin_(u*th)[:,None]*b)/st[:,None]; return norme(np.where(p[:,None],a+(b-a)*u[:,None],q))
def qmul(a,b):
    x,y,z,w=a.T; X,Y,Z,W=b.T; return np.stack([w*X+x*W+y*Z-z*Y,w*Y-x*Z+y*W+z*X,w*Z+x*Y-y*X+z*W,w*W-x*X-y*Y-z*Z],1)
qinv=lambda a:a*np.array([-1.,-1,-1,1])
def qpow(a,u): e=np.zeros_like(a); e[:,3]=1.; return slerp(e,np.where(a[:,3:]>=0,a,-a),u)
def qrot(q,v):
    """v rotated by q (unit quaternion)"""
    x,y,z,w=q.T; a,b,c=v.T; tx,ty,tz=2*(y*c-z*b),2*(z*a-x*c),2*(x*b-y*a); return np.stack([a+w*tx+(y*tz-z*ty),b+w*ty+(z*tx-x*tz),c+w*tz+(x*ty-y*tx)],1)
def suite(V,vt):
    if vt==0:
        V=norme(V); s=np.where(dot(V[1:],V[:-1])<0,-1.,1.); V=V*np.r_[1.,np.cumprod(s)][:,None]
    return V
# ---------------------------------------------------------------- reading a game animation dictionary
def bits(raw,pos,n):
    pos=np.asarray(pos,np.int64)
    if n==0: return np.zeros(pos.shape,np.int64)
    a=np.frombuffer(bytes(raw)+bytes(16),np.uint8); by=np.minimum(pos>>3,len(a)-9); r=np.zeros(pos.shape,np.uint64)
    for i in range(5): r|=a[by+i].astype(np.uint64)<<np.uint64(8*i)
    return ((r>>(pos&7).astype(np.uint64))&np.uint64((1<<n)-1)).astype(np.int64)
class Dico:
    def __init__(s,b): s.b=b; s._a={}; s.clips={}; s._lire()
    def chaine(s,o):
        t=s.b[o+15]
        if t&0x80: return s.b[o:o+(t&0x7f)].decode('latin1')
        p=ptr(s.b,o); return s.b[p:s.b.find(b'\0',p)].decode('latin1') if p is not None else None
    def carte(s,T,n):
        for i in range(n):
            x=ptr(s.b,T+8*i)
            while x is not None: yield x,ptr(s.b,x+8); x=ptr(s.b,x+16)
    def _lire(s):
        b=s.b; ar=ptr(b,0x70); at=set(); ph={}
        for i in range(u16(b,0x78)):
            ad=ptr(b,ar+16*i)
            for x,ao in s.carte(ptr(b,ad+0x48),u16(b,ad+0x50)): at.add(ao); ph[u32(b,x)]=ao
        for x,co in s.carte(ptr(b,0x48),u16(b,0x50)):
            ho=ptr(b,co+0x68); L=[]
            if u32(b,co+0x10)==1 and ho is not None:
                if ho in at: L.append((ho,)+struct.unpack_from('<3f',b,co+0x90))
                else:
                    for q in range(u16(b,co+0x70)):
                        sec=ho+0x18*q; a=ptr(b,sec)
                        for i in range(u16(b,sec+8)):
                            e=a+0x38*i; ao=ptr(b,e); ao=ao if ao in at else ph.get(u32(b,e+8)); L.append((ao,)+struct.unpack_from('<3f',b,e+0x28))
            s.clips[s.chaine(co+0x28)]=(f32(b,co+0x78),L)
    def pistes(s,ao): b=s.b; ta=ptr(b,ao+0x60); return [struct.unpack_from('<III',b,ta+12*i) for i in range(u16(b,ao+0x68))]
    def anim(s,ao):
        """-> (frames, duration, {(bone,kind): (format, values (frames,4) float32)})"""
        if ao not in s._a:
            b=s.b; L=s.pistes(ao); bl=ptr(b,ao+0x50); P=[decode(b,ptr(b,bl+8*k),len(L))[:,(1 if k else 0):] for k in range(u16(b,ao+0x58))]; W=np.concatenate(P,1); s._a[ao]=(u16(b,ao+0x24),f32(b,ao+0x28),{(x[0],x[1]):(x[2],W[4*i:4*i+4].T) for i,x in enumerate(L)})
        return s._a[ao]
def decode(b,o,nt):
    size=u32(b,o+4); npar=u32(b,o+0xc); n,pas=u16(b,o+0x16),u16(b,o+0x18); k=b[o:o+0x20+size]; ca=0x20+npar+n*pas; cnt=struct.unpack_from('<11H',k,ca); ip=ca+22; idx=[]
    for c in range(11):
        idx.append(struct.unpack_from('<%dH'%cnt[c],k,ip) if cnt[c] else ())
        if cnt[c]: ip+=2*((cnt[c]+3)&~3)
    if cnt[3] or cnt[6] or cnt[9]: raise ValueError('classe inconnue')
    S=np.zeros((4*nt+8,n),np.float32); p=0x20; U=np.float32
    for s in idx[0]: x,y,z=struct.unpack_from('<3f',k,p); p+=12; S[s:s+3]=np.array([x,y,z],U)[:,None]; S[s+3]=np.sqrt(max(0.,1-(x*x+y*y+z*z)))
    for s in idx[1]: S[s:s+3]=np.array(struct.unpack_from('<3f',k,p),U)[:,None]; p+=12
    for s in idx[2]: S[s]=f32(k,p); p+=4
    q4=[]; q5=[]
    for s in idx[4]: q4.append((s,)+struct.unpack_from('<Iff',k,p)); p+=12
    for s in idx[5]:
        ib,vb,dw,q,off=struct.unpack_from('<IIIff',k,p); q5.append((s,ib,U(off)+bits(k[p+20:p+20+4*dw],np.arange(32*dw//vb)*vb,vb).astype(U)*U(q) if vb else None)); p+=20+4*dw
    for s in idx[10]: dw=u32(k,p); S[s]=classe10(n,k[p:p+4*dw]); p+=4*dw
    raw=k[0x20+npar:ca]; fr=np.arange(n)*pas*8; bp=0
    for s,nb,q,off in q4: S[s]=U(off)+bits(raw,fr+bp,nb).astype(U)*U(q); bp+=nb
    for s,ib,lut in q5:
        if lut is not None: S[s]=lut[np.minimum(bits(raw,fr+bp,ib),len(lut)-1)]
        bp+=ib
    for s in idx[7]:
        a=s&~3; j=s&3; x,y,z=S[a].copy(),S[a+1].copy(),S[a+2].copy(); r=np.sqrt(np.maximum(U(0),U(1)-(x*x+y*y+z*z))); q=[[r,x,y,z],[x,r,y,z],[x,y,r,z],[x,y,z,r]][j]; m=np.sqrt(((q[0]*q[0]+q[1]*q[1])+q[2]*q[2])+q[3]*q[3]); S[a:a+4]=np.array(q)/m
    for s in idx[8]:
        a=s&~3; q=S[a:a+4].copy(); S[a:a+4]=q/np.sqrt(((q[0]*q[0]+q[1]*q[1])+q[2]*q[2])+q[3]*q[3])
    return S[:4*nt]
def classe10(nf,raw):
    dw=u32(raw,0); b4,b5,b6=raw[4],raw[5],raw[6]; q,off=f32(raw,8),f32(raw,12); np_=dw-4-8*b6; pref=raw[16:16+4*np_]; lb=16+4*np_; ns=(nf+63)//64; offs=bits(pref,ns*b4+np.arange(ns)*b5,b5); ng=(nf+6)//8
    un=np.unpackbits(np.frombuffer(pref,np.uint8),bitorder='little')[ns*(b4+b5):]; W=np.diff(np.r_[-1,np.flatnonzero(un)])-1; assert len(W)==ng; st=np.r_[0,np.cumsum(W)]; d=np.zeros(8*ng,np.int64)
    for l in range(8):
        la=b''.join(raw[lb+4*(8*z+l):lb+4*(8*z+l)+4] for z in range(b6))
        for g,w in enumerate(W.tolist()):
            if w: u=int(bits(la,st[g],w)); d[8*g+l]=(u>>1)^-(u&1)
    v=np.zeros(nf,np.int64)
    for z in range(ns): t0=64*z; f=min(nf,t0+64); v[t0:f]=int(offs[z])+np.cumsum(np.r_[0,np.cumsum(d[t0:f-1])])
    return (off+v*q).astype(np.float32)
class Clip:
    def __init__(s,D,nom):
        s.duree,L=D.clips[nom]; s.tr={}
        for ao,st,en,ra in L:
            n,du,P=D.anim(ao)
            for k,x in P.items(): s.tr.setdefault(k,(x[0],x[1],st,en,ra,n,du))
    def val(s,k,t):
        vt,v,st,en,ra,n,du=s.tr[k]; at=np.minimum(np.maximum(st+t*ra,st),en); f=at/du*(n-1) if du>0 else t*0; i=np.clip(np.floor(f+1e-6),0,n-1).astype(int); j=np.minimum(i+1,n-1); u=np.clip(f-i,0,1); a,b=v[i].astype(float),v[j].astype(float)
        return slerp(a,b,u) if vt==0 else a+(b-a)*u[:,None]
# ---------------------------------------------------------------- computing a track
def retourne(q):
    """rotation of a magazine frame seen in the mirror"""
    return q[:,::-1]
def piste(C,ch,P,vt):
    """C: clips; ch: (op,ci,t,w) (n,steps); P: dict k, k2, s2 (clip seen in the mirror), post, rest"""
    op,ci,t,w=ch; n,d=ci.shape
    def feuille(j):
        x=np.zeros((n,4))
        for c in np.unique(ci[:,j]):
            if c<0: continue
            m=ci[:,j]==c; cl,mir=C[c]; k=P['k2'] if mir else P['k']
            if k is not None and tuple(k) in cl.tr:
                y=cl.val(tuple(k),t[m,j]); y=(retourne(y) if P['s2']=='xh' else y*np.array(P['s2'])) if mir else y
            else: y=np.repeat(np.array(P['repos'],float)[None],m.sum(),0)
            x[m]=y
        return x
    x=feuille(0); j=1
    while j<d:
        o=op[:,j]; y=feuille(j); m=o==1
        if m.any():
            z=slerp(x[m],y[m],w[m,j]) if vt==0 else x[m]*(1-w[m,j])[:,None]+y[m]*w[m,j][:,None]; x[m]=z
        m=o==2
        if m.any():
            r0=feuille(j+1)[m]; r1=y[m]; ww=w[m,j]; x[m]=qmul(qpow(qmul(r1,qinv(r0)),ww),x[m]) if vt==0 else x[m]+(r1-r0)*ww[:,None]
        j+=2 if (o==2).any() else 1
    if P.get('post') is not None: x=retourne(x) if P['post']=='xh' else x*np.array(P['post'],float)
    return suite(x,vt)
# ---------------------------------------------------------------- writing an animation block
TOL_R,TOL_T,TOL_F=6e-5,2e-5,1e-4
def nbits(y):
    """smallest nb with 2^nb >= y"""
    nb=0
    while (1<<nb)<y: nb+=1
    return nb
def canal(C,s,x,tol):
    lo,hi=float(x.min()),float(x.max())
    if hi-lo<tol: C[2].append((s,(lo+hi)/2)); return
    nb=min(max(nbits((hi-lo)/(1.2*tol)+1),2),16); m=(1<<nb)-1; q=np.float32((hi-lo)/m); C[4].append((s,(nb,float(q),lo,np.clip(np.rint((x-lo)/q),0,m).astype(np.int64))))
def canaux(C,i,vt,v):
    n=len(v)
    if vt==0:
        v=suite(v,0)
        if np.abs(v-v[0]).max()<TOL_R: C[0].append((4*i,(v[0]*(1 if v[0][3]>=0 else -1))[:3])); return
        j=int(np.abs(v).min(0).argmax()); v=v*np.sign(v[0][j]) if (v[:,j]*v[0][j]>0).all() else v
        if (v[:,j]>.15).all():
            for c,k in enumerate(x for x in range(4) if x!=j): canal(C,4*i+c,v[:,k],TOL_R)
            C[7].append((4*i+j,None))
        else:
            for c in range(4): canal(C,4*i+c,v[:,c],TOL_R)
            C[8].append((4*i,None))
    elif vt==2:
        if np.abs(v[:,:3]-v[0,:3]).max()<TOL_T: C[1].append((4*i,v[0,:3])); return
        for c in range(3): canal(C,4*i+c,v[:,c],TOL_T)
    else: canal(C,4*i,v[:,0],TOL_F)
def ecrit_bloc(L,C,n,sig):
    nt=len(L)
    for k in C: C[k].sort(key=lambda x:x[0])
    par=bytearray(); pos={}; nb_=0; F=[]
    for k in range(11):
        for s,x in C[k]:
            pos[(k,s)]=(len(par)//4,nb_)
            if k in(0,1): par+=struct.pack('<3f',*x)
            elif k==2: par+=struct.pack('<f',x)
            elif k==4: nb,q,off,u=x; par+=struct.pack('<Iff',nb,q,off); F.append((nb,u)); nb_+=nb
    pas=(nb_+31)//32*4; fr=np.zeros((n,max(pas,1)*8),np.uint8); o=0
    for nb,u in F:
        for j in range(nb): fr[:,o+j]=(u>>j)&1
        o+=nb
    fr=np.packbits(fr[:,:pas*8],axis=1,bitorder='little').tobytes() if pas else b''; idx=bytearray(struct.pack('<11H',*[len(C[k]) for k in range(11)]))
    for k in range(11):
        if C[k]: l=[s for s,_ in C[k]]; l+=[nt*4]*((-len(l))%4); idx+=struct.pack('<%dH'%len(l),*l)
    q=bytearray(); nn=[0,0]
    for a,g in((0,MT),(1,MR)):
        i=[i for i,(b,x,vt) in enumerate(L) if x==g and b==0]
        if not i: continue
        i=i[0]; e=[y for y in pos if y[1]>>2==i]; d=[x for x in e if x[0]!=7]; d.sort(key=lambda x:x[1]&3); d+=[x for x in e if x[0]==7]
        for k,s in d: q+=struct.pack('<BBHH',k,s&3,*pos[(k,s)]); nn[a]+=1
    corps=bytes(par)+fr+bytes(idx); fin=0x20+len(corps); corps+=bytes(q)
    return struct.pack('<5I5H2B',sig,len(corps),0,len(par),fin,2,n,pas,0,nb_,11,nn[0]<<4|nn[1])+corps
# ---------------------------------------------------------------- guide curves
AL={0:4,1:16,2:16,3:16,4:8,5:1}
def lit_courbe(d):
    """-> type, times, values; read the same way as the game does"""
    n=u32(d,0); ty,co,tm,md=d[4:8]; k={0:1,1:4,2:4,3:4,4:2}[ty]
    if co==0: o=(7+4*n+AL[ty])&-AL[ty]; return ty,np.frombuffer(d,'<f4',n,8).copy(),np.frombuffer(d,'<f4',k*n,o).reshape(n,k).copy()
    if tm==0: t=np.frombuffer(d,'<f4',n,8).copy(); o=8+4*n
    else: dt,b=struct.unpack_from('<fI',d,8); t=dt*bits(d[16:],np.arange(n)*b,b).astype(float); t[0]=0.; t[-1]=1. if n>1 else 0.; o=8+((n*b+31)>>5)*4+0xc
    if md in(1,2): kk=min(k,(len(d)-o)//4); v=np.zeros(k); v[:kk]=np.frombuffer(d,'<f4',kk,o); return ty,np.linspace(0,1,n) if n==2 else np.zeros(n),np.repeat(v[None],n,0)
    if md==0: return ty,t,np.frombuffer(d,'<f4',k*n,o).reshape(n,k).copy()
    if md==4: v=np.frombuffer(d,'<f4',3*n,o).reshape(n,3).astype(float)
    else: s,m,b=struct.unpack_from('<ffI',d,o); kk=min(k,3); v=bits(d[o+12:],np.arange(n*kk)*b,b).reshape(n,kk)*s+m
    if ty==3: v=np.c_[v,np.sqrt(np.maximum(0,1-np.minimum(1,(v[:,0]*v[:,0]+v[:,1]*v[:,1])+v[:,2]*v[:,2])))]
    return ty,t,v
def interp(c,u):
    """game curve at time u (0..1), with continuous signs"""
    ty,t,v=c; v=np.asarray(v,float).copy(); t=np.asarray(t,float); u=np.asarray(u,float)
    if ty==3:
        s=np.where(dot(v[1:],v[:-1])<0,-1.,1.); v=v*np.r_[1.,np.cumprod(s)][:,None]
    if v.shape[1]<4: v=np.c_[v,np.zeros((len(v),4-v.shape[1]))]
    if len(t)<2: return np.repeat(v[:1],len(u),0)
    j=np.clip(np.searchsorted(t,u,'right')-1,0,len(t)-2); d=t[j+1]-t[j]; f=np.where(d>0,(u-t[j])/np.where(d>0,d,1.),0.); f=np.clip(f,0,1); r=v[j]+(v[j+1]-v[j])*f[:,None]; r[u>=t[-1]]=v[-1]; return r
# ---------------------------------------------------------------- our work: free-hand tracks and new curves
TOLR,TOLP,TOLW=.006,.002,.001
bitsf=lambda x:np.atleast_1d(np.asarray(x,np.float32)).view(np.int32).astype(np.int64)
flot=lambda x:np.asarray(x,np.int64).astype(np.int32).view(np.float32)
def attendu(m,pred,vt,n):
    """game values laid out like the track's channels (comps), positive sign on the missing component"""
    j=m['j']; g=pred
    if vt==0:
        if j>=0: g=g*np.where(g[:,j:j+1]<0,-1.,1.)
        elif m.get('sg') is not None: g=g*np.asarray(m['sg'],float)[:,None]
        return g[:,[x for x in range(4) if x!=j]] if j>=0 else g
    return g[:,:3] if vt==2 else g[:,:1]
def main_decode(m,F,pred,vt,i,C,n):
    """puts the channels of one of our tracks back into C. F: integer stream (reader)"""
    k=m['c']
    if k in(0,1):
        x=F(3); C[k].append((4*i,tuple(float(y) for y in flot(x+(bitsf(m0(pred,k)) if m['g'] else 0))))); return
    P=attendu(m,pred,vt,n) if pred is not None else None; fl=F(n).astype(bool)
    for c,h in enumerate(m['h']):
        s=4*i+c
        if h is None: C[2].append((s,float(flot(F(1))[0]))); continue
        if h=='g': C[2].append((s,float(flot(F(1)+bitsf(P[0,c]))[0]))); continue
        nb,q,off=h; u=np.zeros(n,np.int64); a=(~fl).sum(); u[~fl]=np.cumsum(F(a)); z=F(n-a)
        if fl.any(): u[fl]=z+np.rint((P[fl,c]-off)/q).astype(np.int64)
        C[4].append((s,(nb,q,off,u)))
    if vt==0: C[7 if m['j']>=0 else 8].append((4*i+max(m['j'],0),None))
def m0(pred,k):
    g=pred[0]
    if k==0: g=g*(1 if g[3]>=0 else -1)
    return g[:3]
lisse=lambda u:(lambda u:u*u*u*(u*(6*u-15)+10))(np.clip(u,0,1))
def courbe_jeu(R,x,t):
    """values taken from the game at the times t (0..1) of the new curve; x: description"""
    k=x['k']; t=np.asarray(t,float)
    if k=='jeu':
        T=x['a']+t*(x['y']-x['a']); T1=np.minimum(T,x['max']) if 'max' in x else T; f=lambda r,T:interp(R.courbe(r[0]),np.clip((T-r[1])/(r[2]-r[1]),0,1)); v=f(x['r'],T1)
        if 'avant' in x: m=T<x['r'][1]; v[m]=f(x['avant'],T[m])
        if 'fin' in x:
            m=T>x['ins']; r0=f(x['r'],np.array([x['ins']])); r1=interp(R.courbe(x['fin']),np.array([0.])) if x['fin'] is not None else r0; w=lisse((T[m]-x['ins'])/(x['B']-x['ins']))[:,None]; r1=-r1 if x['ty']==3 and (r1*r0).sum()<0 else r1; v[m]=r0*(1-w)+r1*w
        if 'sg' in x: v=v*np.r_[np.array(x['sg'],float),np.ones(4-len(x['sg']))]
        if 'plus' in x: d=R.courbe_jeu_fin(x['plus']); s=T*x['d']; u=np.clip(s/.5,0,1); v=v+(d-v0(R,x))*(1-u**3*(u*(6*u-15)+10))[:,None]
        return v
    if k=='fk':
        P=R.main_arme(x); f=np.clip((x['a']+t*(x['y']-x['a']))*FPS+x['f0'],0,len(P)-1); i=np.minimum(f.astype(int),len(P)-2); return P[i]+(P[i+1]-P[i])*(f-i)[:,None]
def v0(R,x): c=R.courbe(x['r'][0]); return np.r_[np.asarray(c[2][0],float),np.zeros(4-len(c[2][0]))]*(np.r_[np.array(x['sg'],float),np.ones(4-len(x['sg']))] if 'sg' in x else 1.)
def courbe_decode(m,F,R):
    ty,n=m['ty'],m['n']; t=flot(F(n)); tete=struct.pack('<IBBBB',n,ty,0 if ty==0 else 1,0,0 if ty==0 else 3)+t.tobytes(); p=courbe_jeu(R,m['x'],t) if m.get('x') else None; fl=F(n) if p is not None else np.zeros(n,np.int64)
    if ty==0: v=F(n); v=v+np.where(fl>0,bitsf(p[:,0]),0) if p is not None else v; return tete+flot(v).tobytes()
    s,z=m['s']; q=F(3*n).reshape(n,3)
    if p is not None: q=q+np.where(fl[:,None]>0,np.rint((signe(p,ty,fl)[:,:3]-z)/s).astype(np.int64),0)
    q=q.ravel(); w=np.zeros((len(q)*16+31)//32*2,np.uint16); w[:len(q)]=q; return tete+struct.pack('<ffI',s,z,16)+w.tobytes()
def signe(p,ty,fl):
    if ty!=3: return p
    p=norme(p); p=p*np.where(p[:,3:]<0,-1.,1.); return p*np.where(fl[:,None]==2,-1.,1.)
# ---------------------------------------------------------------- full rebuild
class Refait:
    def __init__(s,M,arr,dicos):
        """M: description; arr: arrays; dicos: {name: bytes} read from the game"""
        s.M,s.arr=M,arr; s.b=[]
        for n,h in M['jeu']:
            assert hashlib.sha256(dicos[n]).hexdigest()==h,'version du jeu differente : '+n
            s.b.append(dicos[n])
        s.D=[Dico(b) for b in s.b]; s.C=[(Clip(s.D[d],nom),mir) for d,nom,mir in M['clips']]; s.ch=[tuple(arr['ch%d_%s'%(i,q)] for q in('op','ci','t','w')) for i in range(M['nch'])]; s.flux=arr['flux'].astype(np.int64); s.p=0; s.cc={}; s.fk={}
    def F(s,n): s.p+=n; return s.flux[s.p-n:s.p]
    def courbe(s,r):
        r=tuple(r)
        if r not in s.cc: d,o,z=r; s.cc[r]=lit_courbe(s.b[d][o:o+z])
        return s.cc[r]
    def courbe_jeu_fin(s,x):
        """last value of a game curve (seen in the mirror if sg)"""
        v=np.asarray(s.courbe(x['r'])[2][-1],float); v=np.r_[v,np.zeros(4-len(v))]; return v*np.r_[np.array(x['sg'],float),np.ones(4-len(x['sg']))] if x.get('sg') else v
    def calc(s,P,vt): return piste(s.C,s.ch[P['ch']],P,vt)
    def bloc(s,m):
        d,ta=m['L']; b=s.b[d]; L=[struct.unpack_from('<III',b,ta+12*i) for i in range(len(m['p']))]; C={k:[] for k in range(11)}; n=m['n']
        for i,(P,(bo,g,vt)) in enumerate(zip(m['p'],L)):
            P=dict(s.M['pistes'][P]) if isinstance(P,int) else P; pr=s.calc(P,vt) if P.get('ch') is not None else None
            if 'm' in P: main_decode(P['m'],s.F,pr,vt,i,C,n)
            else: canaux(C,i,vt,pr)
        for k,f,v in m.get('q',()): z=[x for x,_ in C[4]].index(k); a=list(C[4][z][1]); a[f]=v; C[4][z]=(k,tuple(a))
        x=bytearray(ecrit_bloc(L,C,n,m['sig']))
        for o,v in m.get('c',()): x[o]=v
        return bytes(x)
    def pose_bloc(s,b,i):
        """values of track i of block b, already rebuilt"""
        if b not in s.dec: x,nt=s.cour[b]; s.dec[b]=decode(x+bytes(4),0,nt)
        return s.dec[b][4*i:4*i+4].T.astype(float)
    def main_arme(s,x):
        """weapon hand frame by frame: relative rotation (torso, back) or position / rotation in the character's space, then the reference pose"""
        k=json.dumps(x['p'])
        if k not in s.fk:
            q=x['p']; r=None; pos=None
            for os_ in q['os']:
                V=norme(s.pose_bloc(os_['b'],os_['i']) if 'b' in os_ else s.calc(os_,0))
                if os_.get('inv'): V=qinv(V)
                if 'tr' in os_:
                    tr=s.calc(dict(os_['tr']),2)[:,:3] if isinstance(os_['tr'],dict) else np.repeat(np.array(os_['tr'],float)[None],len(V),0) if isinstance(os_['tr'],list) else s.pose_bloc(os_['b'],os_['tr'])[:,:3]
                    if os_.get('inv'): tr=-qrot(V,tr)
                    pos=tr if r is None else pos+qrot(r,tr)
                r=V if r is None else qmul(r,V)
            if q.get('M') is not None:
                M=np.array(q['M'],float).reshape(3,4); P=np.zeros((len(r),4))
                if q['quoi']=='pos':
                    for a in range(3): P[:,a]=((pos[:,0]*M[a,0]+pos[:,1]*M[a,1])+pos[:,2]*M[a,2])+M[a,3]
                    r=P
                else: r=qmul(np.repeat(np.array(q['R'],float)[None],len(r),0),r)
            if q.get('quoi')=='main pos': r=np.c_[pos+qrot(r,np.repeat(np.array(q['paume'],float)[None],len(r),0)),np.zeros(len(r))]
            if q.get('quoi')=='main rot': r=qmul(r,np.repeat(np.array(q['paume'],float)[None],len(r),0))
            s.fk[k]=r if q.get('quoi') in('pos','main pos') else suite(r,0)
        return s.fk[k]
    def fichier(s,m):
        """a complete .zcd, as bytes"""
        s.p=m['flux']; b=s.b[m['base']]; o=bytearray(b); s.fk={}; s.dec={}; s.cour=[(s.bloc(x),len(x['p'])) for x in m['blocs']]; neuf=b''.join([x[0] for x in s.cour]+[courbe_decode(x,s.F,s) for x in m['courbes']]); lit=s.arr['lit%d'%m['i']].tobytes(); src=s.b+[neuf]; a=0
        for q,p,z in s.arr['plan%d'%m['i']].tolist():
            if q<0: o+=lit[a:a+z]; a+=z
            else: o+=src[q][p:p+z]
        for p,v in m['tete']: o[p:p+len(v)//2]=bytes.fromhex(v)
        return struct.pack('<4I',0x38435352,0x1F41,4|len(o),1)+bytes(o)
def lit_paquet(f):
    d=lzma.decompress(open(f,'rb').read()); n=u32(d,0); M=json.loads(d[4:4+n]); a={}; o=4+n
    for nom,ty,fo in M['tableaux']: k=int(np.prod(fo))*np.dtype(ty).itemsize; a[nom]=np.frombuffer(d[o:o+k],ty).reshape(fo); o+=k
    return M,a
def refait(paquet,dossier_jeu,sortie):
    import glob
    M,arr=lit_paquet(paquet); D={}
    for n,_ in M['jeu']: D[n]=open(glob.glob(os.path.join(dossier_jeu,glob.escape(n)+'*'))[0],'rb').read()
    R=Refait(M,arr,D); os.makedirs(sortie,exist_ok=True); ok=True
    for m in M['fichiers']:
        x=R.fichier(m); h=hashlib.sha256(x).hexdigest()==m['sha']; ok&=h; open(os.path.join(sortie,m['nom']+'.zcd'),'wb').write(x); print('identique' if h else 'DIFFERENT',len(x),m['nom'].split('@',4)[-1],flush=True)
    return ok
if __name__=='__main__': sys.exit(0 if refait(*sys.argv[1:4]) else 1)
