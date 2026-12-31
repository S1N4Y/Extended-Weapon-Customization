"""Player's program, texture part: whatever comes from the game is computed again from the game's own textures. numpy only."""
import numpy as np
from briques import *
N=2048; _P={}
def tapis(A,t,W=N):
    """game grain: small smooth patches, high-pass filtered, rescaled, laid down with overlap"""
    s,S=int(t['s']),int(t['S']); ov=S//3; w=lisse(S,ov)[...,None]; F=t['F']; q=np.zeros((N+S,W+S,1),F4); out=[]
    P=[]
    for j,(a,l) in enumerate(zip(A,t['lim'])):
        if l is None: P.append(None); out.append(None); continue
        cle=(id(a),j,s,S,F.tobytes()); 
        if cle not in _P:
            c=np.stack([a[y:y+s,x:x+s] for y,x in F]).astype(F4); b=flou(np.pad(c,((0,0),(20,20),(20,20),(0,0)),'symmetric'),noyau(t['g']))[:,20:-20,20:-20]; c=c-b
            if l!=0: c=np.clip(c,F4(l[0]),F4(l[1]))
            if len(_P)>8: _P.clear()
            _P[cle]=agrandit(c,S,1,2).astype(F4)
        P.append(_P[cle]); out.append(np.zeros((N+S,W+S,3),F4))
    n=0
    for y in range(0,N,S-ov):
        for x in range(0,W,S-ov):
            i,fy,fx=t['seq'][n]; n+=1; sy,sx=(1 if fy else -1),(1 if fx else -1)
            for j in range(3):
                if P[j] is None: continue
                c=P[j][i][::sy,::sx]
                if j==1: c=c*np.array([sx,sy,1],F4)
                if t['couche']:
                    c=np.rot90(c)
                    if j==1: c=np.stack([c[...,1],-c[...,0],c[...,2]],-1)
                out[j][y:y+S,x:x+S]+=c*w
            q[y:y+S,x:x+S]+=w*w
    q=np.sqrt(np.maximum(q,F4(1e-3))); h=S//2; return [None if a is None else (a/q)[h:h+N,h:h+W] for a in out]
def lit(I,x,y):
    """bilinear sampling, the texture repeats; x,y in pixels"""
    H,W=I.shape[:2]; x0=np.floor(x); y0=np.floor(y); fx=(x-x0)[:,None]; fy=(y-y0)[:,None]; x0=x0.astype(int); y0=y0.astype(int); a=I[y0%H,x0%W]*(1-fx)+I[y0%H,(x0+1)%W]*fx; b=I[(y0+1)%H,x0%W]*(1-fx)+I[(y0+1)%H,(x0+1)%W]*fx; return a*(1-fy)+b*fy
def greffe(O,L):
    """the game's markings on the neck are covered with the neighbouring surface (game over game)"""
    O=[a.astype(F4) for a in O]
    for x0,y0,x1,y1,dx,dy,g in L:
        m=np.zeros(O[0].shape[:2],F4); m[max(0,y0-2):y1+2,max(0,x0-2):x1+2]=1; w=np.clip(flou(m,noyau(g))*F4(1.25)-F4(.12),0,1)[...,None]
        O=[a*(1-w)+np.roll(a,(-dy,-dx),(0,1))*w for a in O]
    return O
def pentes(a): e=(a[...,:2]-F4(127.5))/F4(127.5); z=np.sqrt(np.maximum(1-(e[...,:1]*e[...,:1]+e[...,1:]*e[...,1:]),F4(.05))); return e/z
def code(s): return s/np.sqrt(1+s[...,:1]*s[...,:1]+s[...,1:]*s[...,1:])*F4(127.5)+F4(127.5)
def proche(ok,loin=10**9):
    """nearest island pixel for every margin pixel (exact distance, ties always settled the same way)"""
    H,W=ok.shape; y=np.arange(H,dtype=np.int32)[:,None]; haut=np.maximum.accumulate(np.where(ok,y,-9999),0); bas=np.minimum.accumulate(np.where(ok,y,19999)[::-1],0)[::-1]; r=np.where(y-haut<=bas-y,haut,bas).astype(np.int32); d=np.minimum(np.abs(r-y),9999).astype(np.int32); d2=(d*d).ravel()
    i=np.where(~ok.ravel())[0]; by=i//W; bx=(i%W).astype(np.int32); best=d2[i].copy(); X=bx.copy(); j=1; v=np.arange(len(i))
    while j<=loin:
        v=v[best[v]>=j*j]
        if not len(v): break
        for s in(-j,j):
            x=bx[v]+s; m=(x>=0)&(x<W); u=v[m]; e=d2[i[u]+s]+j*j; n=(e<=best[u]) if s<0 else (e<best[u]); u=u[n]; best[u]=e[n]; X[u]=bx[u]+s
        j+=1
    m=best<9999*9999; return i[m],(r[by,X]*W+X)[m]               # margin pixels, and the address to read from
def etale(a,m): i,j=m; b=a.reshape(-1,a.shape[2]); b[i]=b[j]; return b.reshape(a.shape)
def rampe(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def hauteur(rel):
    """game normal map -> height (to read an engraved marking)"""
    n=(rel[...,:2]-127.5)/127.5; z=np.sqrt(np.maximum(1-(n[...,0]*n[...,0]+n[...,1]*n[...,1]),.1)); p,q=-n[...,0]/z,-n[...,1]/z; p=p-np.median(p); q=q-np.median(q); f=lambda n:np.clip(np.minimum(np.arange(n)+.5,n-.5-np.arange(n))/5,0,1); w=f(p.shape[0])[:,None]*f(p.shape[1])[None]; p,q=[np.pad(a*w,24) for a in(p,q)]
    h,l=p.shape; u,v=np.meshgrid(np.fft.fftfreq(l)*2*np.pi,np.fft.fftfreq(h)*2*np.pi); d=u*u+v*v; d[0,0]=1; H=(-1j*u*np.fft.fft2(p)-1j*v*np.fft.fft2(q))/d; H[0,0]=0; return np.round(np.real(np.fft.ifft2(H))[24:-24,24:-24]*4096)/4096      # rounding: the transform is not exact down to the last digit
def motif(R,m,tab):
    """engraved game marking -> clean mask, 8 times finer; m: box, direction, threshold"""
    x0,y0,x1,y1,rot,s=m; H=np.rot90(hauteur(R[y0:y1,x0:x1].astype(np.float64)),rot).astype(F4); v=np.sort(H.ravel()); t=.4*(len(v)-1); j=int(t); pc=F4(v[j]+(v[j+1]-v[j])*F4(t-j)); H=H-flou(np.maximum(H,pc),noyau(tab[0])); I,P=filtre_agrandi(H.shape[0],H.shape[0]*8); a=applique(H,I,P,0); I,P=filtre_agrandi(H.shape[1],H.shape[1]*8); a=flou(applique(a,I,P,1),noyau(tab[1])); return (1-rampe(-s*1.18,-s*.82,a.astype(np.float64))).astype(F4)
def logo(R,L):
    """plate: the emblem and the name come from the game; our small lines are not here"""
    a=motif(R[L['tex'][0]],L['m'],L['tab'])
    if 'm2' in L: h,l=L['coupe']; e=motif(R[L['tex'][0]],L['m2'],L['tab']); a[:h,:l]=e[:h,:l]; a[L['y1']:,l:]=0; a[L['y2']:]=0
    return a
def sobel(h):
    p=np.pad(h,1,'edge'); hx=(p[:-2,2:]-p[:-2,:-2])+2*(p[1:-1,2:]-p[1:-1,:-2])+(p[2:,2:]-p[2:,:-2]); hy=(p[2:,:-2]-p[:-2,:-2])+2*(p[2:,1:-1]-p[:-2,1:-1])+(p[2:,2:]-p[:-2,2:]); return hx/8,hy/8
def base(b,ok):
    """our average tint, shipped small (one value every 16 pixels), scaled back up"""
    p=N//b.shape[0]; I,P=filtre_agrandi(b.shape[0],N); u=P*0; f=(np.arange(N)+.5)/p-.5; s=np.floor(f); t=f-s; J=np.clip(s[:,None].astype(int)+np.arange(2),0,b.shape[0]-1); Q=np.stack([1-t,t],-1); I2,Q2=J[:b.shape[1]*p],Q[:b.shape[1]*p]; I2=np.clip(I2,0,b.shape[1]-1); return applique(applique(b.astype(F4),J,Q,0),I2,Q2,1)
def atlas(r,A,pur=False):
    """2048 x 2048 image of the game's share: gloss, normal (x,y), wear"""
    ok=r['ok']; L=[tapis([A[n] for n in r['src'][t['src']]],t) for t in r['tapis']]; g=[None]*3
    for j in range(3):
        if L[0][j] is None: continue
        a=np.where(r['tour'][...,None],L[1][j],L[0][j])
        if len(L)>2: a=np.where(r['acier'][...,None],L[2][j],a)
        if r.get('tanh') is not None and j!=1:
            c=1; t=r['tanh'][0 if j==0 else 1]; x=a[...,c]; q=np.clip(np.round(x*16),0,len(t)-1).astype(int); a[...,c]=np.where(x>0,t[q].astype(F4)/F4(1024),x*F4(.9))
        g[j]=a*np.where(r['petit'],F4(r['kp']),F4(1))[...,None]
    rf,us=(g[0],g[2]) if pur else (g[0]+base(r['base'][0],ok),g[2]+base(r['base'][1],ok)); s=np.zeros((N,N,2),F4) if g[1] is None else g[1][...,:2]/F4(127.5); O=greffe([A[n] for n in r['src'][r['col']]],r['greffe'])
    if r.get('logos'):
        h=np.zeros((N,N),F4); mq=np.zeros((N,N),F4)
        for L in r['logos']:
            a=flou(logo(A,L),noyau(L['g'])); a=np.pad(a,1); x=np.clip(L['x']/32.+1,0,a.shape[1]-1.001); y=np.clip(L['y']/32.+1,0,a.shape[0]-1.001); m=lit(a[...,None],x,y)[:,0].astype(F4); i=L['i']; h.ravel()[i]-=m*F4(L['p']); mq.ravel()[i]=np.maximum(mq.ravel()[i],m); rf[...,1].reshape(-1)[i]; q=rf.reshape(-1,3); q[i,1]-=m*L['q0']; q=us.reshape(-1,3); q[i,0]+=m*L['q1']
        if r['bord']: rf[...,1]+=14*np.clip(flou(mq,noyau(r['gb']))-mq,0,1)*ok
        hx,hy=sobel(h); l=np.maximum(1,np.sqrt(hx*hx+hy*hy)/F4(.9)); s-=np.stack([hx/l,hy/l],-1)
    if len(r.get('i',())):
        i=r['i']; w=(r['w'].astype(F4)/F4(4096))[:,None]; x,y=r['uv'][:,0]/64.,r['uv'][:,1]/64.; c0,c1,c2=[lit(a,x,y).astype(F4) for a in O]; e=pentes(c1); m=r['m'].astype(F4)/F4(256); sl=np.stack([m[:,0]*e[:,0]+m[:,2]*e[:,1],m[:,1]*e[:,0]+m[:,3]*e[:,1]],1)+r['t'].astype(F4)/F4(1024)
        for a,c in((rf,c0),(us,c2),(s,sl)): v=a.reshape(-1,a.shape[2]); v[i]=v[i]*(1-w)+c*w
    fi=[rf,code(s),us] if pur else [np.clip(rf,0,255),code(s),np.clip(us,0,255)]; fi[1]=np.concatenate([fi[1],np.full((N,N,1),255,F4)],-1); m=proche(ok,16); fi=[etale(a,m) for a in fi]; g=r['garde']
    for a,o in zip(fi,O): z=np.zeros((N,N,a.shape[2]),F4); z[:1024,:1024]=o[...,:a.shape[2]]; a[g]=z[g]
    return fi
def fenetre(n,q,a):
    """n target pixels, 4 cubic samples per pixel (bilinear if q=1)"""
    if q==1: f=np.arange(n)+(a-4.); s=np.floor(f); t=f-s; return s[:,None].astype(int)+np.arange(2),np.stack([1-t,t],-1)
    f=np.arange(n*4)/(q*4)+(a-4./q+.5/(q*4)-.5); f=np.round(f*r_)/r_ if (r_:=1024) else f; s=np.floor(f); w=cub(f-s); s=s.astype(int).reshape(n,4)-1; w=w.reshape(n,4,4)/4.; b=s.min(1); k=int((s-b[:,None]).max())+4; P=np.zeros((n,k)); e=np.arange(n)
    for j in range(4):
        for t in range(4): P[e,s[:,j]-b+t]+=w[:,j,t]
    return b[:,None]+np.arange(k),P
def reduit(r,fi,pur=False):
    """each island is moved and scaled down: 2048 x 2048 -> 1024 x 2048"""
    H,W=2048,1024; R=[np.zeros((H,W,a.shape[2]),F4) for a in fi]; lab=r['lab']
    for n,(a0,a1,q,w,h,x0,y0,ro) in enumerate(r['ilots']):
        w,h,x0,y0,ro=int(w),int(h),int(x0),int(y0),int(ro); IX,PX=fenetre(w,q,a0); IY,PY=fenetre(h,q,a1); IX,IY=[np.clip(v,0,N-1) for v in(IX,IY)]
        for j,a in enumerate(fi):
            ly,lx=IY.min(),IX.min(); c=applique(applique(a[ly:IY.max()+1,lx:IX.max()+1],IY-ly,PY,0),IX-lx,PX,1).astype(F4)
            if ro:
                c=np.rot90(c,-1)
                if j==1: c=np.stack([255-c[...,1],c[...,0],c[...,2]],-1)
            hh,ww=c.shape[:2]; m=lab[y0:y0+hh,x0:x0+ww]==n+1; R[j][y0:y0+hh,x0:x0+ww][m]=c[m]
    return [a if pur else np.round(np.clip(a,0,255)).astype(np.int16) for a in R]
# ------------------------------------------------------------------ FRA: no scaling, the top is copied to its place
def matiere_fra(A,c):
    """polymer top: the game's normal map, with the material of the stock"""
    if c is None: return [a.astype(F4) for a in A]
    a=A[0].astype(F4); f=flou(a,noyau(c['g'])); r=c['base'].astype(F4)+(a-f)*np.array([.15,.30,.3],F4)+(f-c['med'].astype(F4))*np.array([.1,.18,.1],F4); u=A[2].astype(F4); return [r,A[1].astype(F4),np.stack([u[...,0]*F4(.55),u[...,1]*F4(.16),126+(u[...,2]-126)*F4(.4)],-1)]
def raccorde(r,O,rf,s,us):
    i=r['i']; w=(r['w'].astype(F4)/F4(4096))[:,None]; x,y=r['uv'][:,0]/64.,r['uv'][:,1]/64.; c0,c1,c2=[lit(a,x,y).astype(F4) for a in O]; e=pentes(c1); m=r['m'].astype(F4)/F4(256); sl=np.stack([m[:,0]*e[:,0]+m[:,2]*e[:,1],m[:,1]*e[:,0]+m[:,3]*e[:,1]],1)+r['t'].astype(F4)/F4(1024)
    for a,c in((rf,c0),(us,c2),(s,sl)): v=a.reshape(-1,a.shape[2]); v[i]=v[i]*(1-w)+c*w
def fra(r,A,pur=False):
    W=1024; ok=r['ok']; L=[tapis([A[n] for n in r['src'][t['src']]],t,W) for t in r['tapis']]; g=[np.where(r['tour'][...,None],L[1][j],L[0][j]) if L[0][j] is not None else None for j in range(3)]
    rf,us=(g[0],g[2]) if pur else (g[0]+base(r['base'][0],ok),g[2]+base(r['base'][1],ok)); s=np.zeros((N,W,2),F4); O=matiere_fra([A[n] for n in r['src'][0]],r['po']); raccorde(r,O,rf,s,us); fi=[rf,code(s),us]
    if not pur: fi=[np.clip(a,0,255) for a in fi]
    fi=[a*ok[...,None] for a in fi]; g=r['embout']; z=[]
    for a,o in zip(fi,O): h,w=o.shape[:2]; b=np.zeros((N,W,a.shape[2]),F4); b[:h,:w]=o[...,:a.shape[2]]; a[g]=b[g]; z.append(a)
    b=np.full((N,W,1),255,F4); b[g]=np.pad(O[1][...,2:],((0,N-O[1].shape[0]),(0,W-O[1].shape[1]),(0,0)))[g]; z[1]=np.concatenate([z[1],b],-1)
    return z if pur else [np.round(np.clip(a,0,255)).astype(np.int16) for a in z]
# ------------------------------------------------------------------ AK: image order = normal, gloss, wear
def reflet(i,n): i=np.mod(i,2*n); return np.where(i<n,i,2*n-1-i)
def grille(I,x,y,cubique):
    """sampling on a grid: x per column, y per row, in 1/32 of a pixel"""
    def ax(v,n):
        f=v/32.; s=np.floor(f); t=f-s; s=s.astype(int)
        if cubique: return np.clip(s[:,None]+np.arange(-1,3),0,n-1),cub(t)
        return reflet(s[:,None]+np.arange(2),n),np.stack([1-t,t],-1)
    J,P=ax(y,I.shape[0]); a=applique(I,J,P,0); J,P=ax(x,I.shape[1]); return applique(a,J,P,1).astype(F4)
def plaque(o,q):
    """the game's polymer plate, its own digits put back in order (5, 0, 7)"""
    if not q: return o
    r=[]
    for j,a in enumerate(o):
        z=a; a=a.copy(); bg=np.median(z[1486:1500,868:896],(0,1)).astype(F4) if j==1 else None
        for s0,s1,d in(((1467,1486,1501),(1378,1397,1520)) if q==75 else ((1378,1397,1505),(1430,1448,1523))): p=z[s0:s1,868:898]; a[d:d+s1-s0,867:897]=bg+(p-bg)*F4(.5) if j==1 else p
        if q==150: a[1541:1547,867:897]=z[1487:1493,867:897]; a[1493:1505,867:897]=z[1487:1499,868:898]
        r.append(a)
    return r
def grand(o,m): return [np.clip(agr2(a),-999,999) for a in o] if m=='metal' else o
def agr2(a): I,P=filtre_agrandi(a.shape[0],2*a.shape[0]); b=applique(a,I,P,0); I,P=filtre_agrandi(a.shape[1],2*a.shape[1]); return applique(b,I,P,1).astype(F4)
def flous(a,k,axes):
    """blur with mirrored edges"""
    for ax in axes: n=a.shape[ax]; i=np.arange(n); o=a*F4(k[0]); [o.__iadd__((np.take(a,reflet(i+j,n),ax)+np.take(a,reflet(i-j,n),ax))*F4(k[j])) for j in range(1,len(k))]; a=o
    return a
def nappe(o,m,t):
    """plain material: patches of the original grain, without its pattern; 1100 pixels wide"""
    out=[]; W=1100; s,ov=t['s'],t['ov']; k=np.clip(np.minimum(np.arange(s)+.5,s-.5-np.arange(s))/ov,0,1); k=(k[:,None]*k[None])[...,None].astype(F4)
    for a in o:
        if m=='metal':
            c=a[30:930,22:222]; b=np.median(a[30:930,22:222][:,55:70],(0,1)); c=c-np.median(c,0,keepdims=True).astype(F4); e=1/1.63; I,P=filtre_agrandi(900,1467,e); c=applique(c,I,P,0); I,P=filtre_agrandi(200,326,e); r=applique(c,I,P,1).astype(F4); r=r-flous(r,noyau(t['g']),(0,1)); cel=[(y,x) for y in range(-ov,N,s-ov) for x in range(-ov,W,s-ov)]; mor=lambda n:r[t['pos'][n][0]:t['pos'][n][0]+s,t['pos'][n][1]:t['pos'][n][1]+s]
        else:
            b=np.median(a[230:300,30:100],(0,1)); C=np.stack([a[int(80+124.4*j)+22:int(80+124.4*j)+102,6+116*i+18:6+116*i+98] for j in range(14) for i in range(3)]); C=C-np.median(C,0,keepdims=True).astype(F4); C=C-flous(C,noyau(t['g']),(1,2)); cel=[(y-ov,x-ov) for y in range(0,N+s,s-ov) for x in range(0,W+s,s-ov)]; mor=lambda n:C[t['pos'][n]]
        z=np.zeros((N,W,3),F4); q=np.zeros((N,W,1),F4)
        for n,(y,x) in enumerate(cel):
            y0,x0,y1,x1=max(y,0),max(x,0),min(y+s,N),min(x+s,W)
            if y1<=y0 or x1<=x0: continue
            l=np.s_[y0-y:y1-y,x0-x:x1-x]; z[y0:y1,x0:x1]+=mor(n)[l]*k[l]; q[y0:y1,x0:x1]+=k[l]*k[l]
        out.append((b.astype(F4)+z/np.sqrt(np.maximum(q,F4(1e-4)))).astype(F4))
    g=F4(.6 if m=='metal' else 1); f=np.array([127.5,127.5,255],F4); b=np.median(o[0][30:930,22:222][:,55:70] if m=='metal' else o[0][230:300,30:100],(0,1)).astype(F4); out[0]=f+(out[0]-b)*g; return out
def ref32(v): return v
def mot_jeu(A,L):
    """KOZLOV (75 drum) and the emblem (150 double drum), read from the game's plate"""
    p=A['ak_poly_1'].astype(F4)
    if L['quoi']=='kozlov':
        k=np.rot90(np.clip((42-p[1278:1466,900:950,1])/34,0,1),1); s=.5
    else: q=np.rot90(p[1105:1640,775:985,1],1)[36:190,24:166]; k=flou(np.clip((62-q)/40,0,1),noyau(L['g0'])); s=.6
    y=np.where(k.max(1)>s)[0]; x=np.where(k.max(0)>s)[0]; k=k[y[0]:y[-1]+1,x[0]:x[-1]+1].astype(F4); h,w=L['taille']; e=1/L['ech']
    if L['quoi']=='kozlov': I,P=filtre_agrandi(k.shape[0],h,e); k=applique(k,I,P,0); I,P=filtre_agrandi(k.shape[1],w,e); return applique(k,I,P,1).astype(F4)
    def zone(n,m):      # upscaling by zones
        f=(np.arange(m)+1)-(np.floor(np.arange(m)*e)+1)/e; s=np.floor(np.arange(m)*e).astype(int); t=np.where(f<=0,0,f-np.floor(f)); return np.stack([np.minimum(s,n-1),np.minimum(s+1,n-1)],1),np.stack([1-t,t],1)
    I,P=zone(k.shape[0],h); k=applique(k,I,P,0); I,P=zone(k.shape[1],w); return np.clip(applique(k,I,P,1),0,1).astype(F4)
def ecrit_jeu(A,r):
    """these markings, put in place"""
    m=np.zeros((N,N),F4); L=r['mot']; k=mot_jeu(A,L); H,W=L['toile']; t=np.zeros((H,W),F4); y,x=L['ou']; t[y:y+k.shape[0],x:x+k.shape[1]]=k
    if 'g' in L: t=np.clip(t,0,1); t=flou1(flou1(t,noyau(L['g']),1,), noyau(L['g']),0)
    t=np.pad(t,1); X=np.clip(L['x']/32.+1,0,W+.999); Y=np.clip(L['y']/32.+1,0,H+.999); v=lit(t[...,None],X,Y)[:,0].astype(F4); m.ravel()[L['i']]=v; return m
def ak75(r,A,pur=False):
    m=r['m']; o=plaque([A[f'ak_{m}_{j}'].astype(F4) for j in range(3)],75 if m=='poly' else 0); B=grand(o,m); pl=nappe(o,m,r['nappe']); O=[np.concatenate([p[:,:1024],b],1) for p,b in zip(pl,B)]; y0,y1,x0,x1=r['tr']; S=[a[:,:236 if m=='metal' else 360] for a in o]
    for j in range(3):
        if m=='metal': q=grille(S[j],r['gx'],r['gy'],True)
        else: c=flou(S[j],noyau(r['gs'])); w=(r['gw'].astype(F4)/F4(4096))[None,:,None]; q=grille(c,r['gx'],r['gy'],False)*(1-w)+grille(c,r['gx2'],r['gy'],False)*w
        f=(r['fy'][:,None]*r['fx'][None]).astype(F4)[...,None]; f=f*r['fy2'].astype(F4)[:,None,None] if j==2 else f; O[j][y0:y1,x0:x1]=pl[j][y0:y1,x0-600:x1-600]*(1-f)+q*f; O[j][215:570,1130:1310]=pl[j][215:570,300:480]
    t=ecrit_jeu(A,r); e=np.maximum(t,r['pein'].astype(F4)/F4(255)); return fin_ak(r,O,t,e,F4(.9 if m=='poly' else .55),pur,(130,.8,.8),np.arange(N)[None]<1024,2.6,None)
def fin_ak(r,O,t,e,fo,pur,c,bl,prof,dur):
    """tint, engraving of the markings, clamping"""
    if not pur:
        for j in range(3): O[j]=O[j]+(base(r['base'][j],None) if 'nous' not in r else base(r['base'][j],None)*r['nous'][...,None])
    h=-flous(t,noyau(r['gt']),(0,1))*F4(prof); hx,hy=sobel(h); f=1/np.sqrt(1+hx*hx+hy*hy); n=(O[0][...,:2]-F4(127.5))/F4(127.5)
    if dur is not None: n=n*dur[...,None]
    n=n-np.stack([hx*f,hy*f],-1); l=np.maximum(1,np.sqrt(n[...,:1]*n[...,:1]+n[...,1:]*n[...,1:])/F4(.98)); n=n/l; O[0][...,:2]=n*F4(127.5)+F4(127.5); O[0][...,2]=np.where(bl,F4(255),O[0][...,2])
    if not pur: O[1][...,1]*=1-fo*e; O[2][...,0]+=(c[0]-O[2][...,0])*e*F4(c[1]); O[2][...,1]*=1-F4(c[2])*e
    return O if pur else [np.round(np.clip(a,0,255)).astype(np.int16) for a in O]
def ak150(r,A,pur=False):
    m=r['m']; k=m=='poly'; o=plaque([A[f'ak_{m}_{j}'].astype(F4) for j in range(3)],150 if k else 0); B=grand(o,m); la=lambda p:np.concatenate([p,p[::-1,:N-1100]],1); pl=[la(p) for p in nappe(o,m,r['nappe'])]; pl[2]=pl[2]+base(r['nue'],None); no=r['nous']; ac=r['acier']; b=[p.copy() for p in pl]
    if k:
        z=r['vis']; pm=[la(p) for p in nappe([A[f'ak_metal_{j}'].astype(F4) for j in range(3)],'metal',r['nappe2'])]
        for j in range(3): b[j][z]=pm[j][z]
        q=b[2][...,1]; md=F4(r['md']); b[2][...,1]=np.where(ac,q,md+np.clip(q-md,-8,20)*F4(.8))
    else: b[2][...,1]*=F4(.9)
    O=[np.where(no[...,None],x,np.concatenate([x[:,:1024],g],1)) for x,g in zip(b,B)]; z=r['flanc']
    for j in range(3):
        S=o[j][:,:236] if not k else flou(o[j][:,:360],noyau(r['gs']))
        for x,y,f in r['corps']: q=grille(S,x,y,not k); f=(f.astype(F4)/F4(4096))[...,None]; O[j][z]=O[j][z]*(1-f)+q*f
    if k:
        for n,(x0,x1,y0,y1) in enumerate(((1024,1484,0,468),(1489,1640,424,798),(1996,2048,340,733))):
            for j in range(3): c=r['mdz'][n][j].astype(F4); O[j][y0:y1,x0:x1]=c+np.clip(pl[j][y0:y1,60:60+x1-x0]-c,-9,9)*F4(.55 if j==2 else .8)
        for j in(1,2): v=O[j][r['mk']]; O[j][r['mk']]=r['mdk'][j].astype(F4)+(v-r['mdk2'][j].astype(F4))*F4(.3)
    t=ecrit_jeu(A,r); e=np.maximum(t,r['pein'].astype(F4)/F4(255))*no; return fin_ak(r,O,t,e,F4(.5 if k else .42),pur,(115,.75,.7),no,2.5,np.where(no&~ac,F4(.8),F4(1)) if k else None)
def ak_u(r,A,pur=False):
    """U-shaped magazine: game textures scaled up, three joints, digits 7 and 5 already on the plate"""
    m=r['m']; O=[a.copy() for a in grand([A[f'ak_{m}_{j}'].astype(F4) for j in range(3)],m)]
    for y0,x0,x,y,ty,tx in r['joints']:
        w=(ty[:,None]*tx[None]).astype(F4)[...,None]
        for a in O: q=grille(a,x,y,True); z=np.s_[y0:y0+len(y),x0:x0+len(x)]; a[z]=a[z]*(1-w)+q*w
    if m=='poly': O=plaque([np.round(np.clip(a,0,255)) for a in O],75)
    return [np.round(np.clip(a,0,255)).astype(np.int16) for a in O]
# ------------------------------------------------------------------ assembly
FAMILLES=dict(moitie=lambda r,A,p=False:reduit(r,atlas(r,A,p),p),fra=fra,ak75=ak75,ak150=ak150,ak_u=ak_u)
def zone(r): return r['lab']>0 if r['fam']=='moitie' else r['ok'] if r['fam']=='fra' else None
def assemble(r,P,A):
    """our three images (P, modulo 256) + the game's share; margins copy the edge of each island"""
    G=FAMILLES[r['fam']](r,A); z=zone(r); o=[]; m=None if z is None else proche(z)
    for g,p in zip(G,P):
        if z is None: o.append(((g+p)&255).astype(np.uint8)); continue
        a=((g+p)&255).astype(np.uint8); b=etale(np.where(z[...,None],a,0).astype(np.uint8),m)
        if r['fam']=='fra': b[r['embout']]=g[r['embout']]
        o.append(np.where(z[...,None],b,(b+p)&255).astype(np.uint8))
    return o
def separe(r,F,A):
    """the inverse, to make our images"""
    G=FAMILLES[r['fam']](r,A); z=zone(r); o=[]; m=None if z is None else proche(z)
    for g,f in zip(G,F):
        d=((f.astype(np.int16)-g)&255).astype(np.uint8)
        if z is not None:
            b=etale(np.where(z[...,None],f,0).astype(np.uint8),m)
            if r['fam']=='fra': b[r['embout']]=g[r['embout']]
            d=np.where(z[...,None],d,(f.astype(np.int16)-b)&255).astype(np.uint8)
        o.append(d)
    return o,G
def niveaux(im,n):
    """the smaller sizes of the image, like the game does: average of 4 pixels, no rounding from one level to the next"""
    o=[im]; g=im.astype(F4)
    for _ in range(n-1): g=(g[0::2,0::2]+g[0::2,1::2]+g[1::2,0::2]+g[1::2,1::2])*F4(.25) if min(g.shape[:2])>1 else g; o.append(np.clip(np.round(g),0,255).astype(np.uint8))
    return o
