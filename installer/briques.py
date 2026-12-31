"""Building blocks of the player's program: numpy only, and nothing but + - * / square roots and rounding (same results on every CPU)."""
import numpy as np
F4=np.float32
def noyau(tab): return [v/1048576. for v in tab]                 # tables shipped as integers (x 2^20)
def flou1(a,k,ax):
    """One-dimensional filter, edges extended; k: half kernel (centre first). Same operations in the same order everywhere: only the reads are done in slices, for speed."""
    a=np.asarray(a); ax%=a.ndim
    if a.ndim>3: return np.stack([flou1(q,k,ax-1) for q in a]) if ax else np.stack([flou1(a[:,i],k,0) for i in range(a.shape[1])],1)
    n=a.shape[ax]; m=len(k)-1; o=a*F4(k[0])
    if not m: return o
    s=lambda i:(slice(None),)*ax+(slice(i,i+n),); un=lambda i:(slice(None),)*ax+(slice(i,i+1),); e=np.concatenate([np.repeat(a[un(0)],m,ax),a,np.repeat(a[un(n-1)],m,ax)],ax); t=np.empty_like(o)
    for j in range(1,m+1):
        if e.dtype==t.dtype==F4: np.add(e[s(m+j)],e[s(m-j)],out=t); t*=F4(k[j]); o+=t
        else: o+=(e[s(m+j)]+e[s(m-j)])*F4(k[j])
    return o
def flou(a,k): a=np.asarray(a,F4); return flou1(flou1(a,k,-3 if a.ndim>2 else 1),k,-2 if a.ndim>2 else 0) if a.ndim>2 else flou1(flou1(a,k,1),k,0)
def cub(t):
    """weights of the cubic upscale (a=-0.75), t in [0,1["""
    A=-.75; x=t+1.; c0=((A*x-5*A)*x+8*A)*x-4*A; c1=((A+2)*t-(A+3))*t*t+1.; u=1.-t; c2=((A+2)*u-(A+3))*u*u+1.; return np.stack([c0,c1,c2,1.-c0-c1-c2],-1)
def filtre_agrandi(n,m,e=None):
    """indices and weights to go from n to m samples; e: step"""
    e=n/m if e is None else e; f=(np.arange(m)+.5)*e-.5; s=np.floor(f); return np.clip(s[:,None].astype(int)+np.arange(-1,3),0,n-1),cub(f-s)
def applique(a,I,P,ax):
    """weighted sum along one axis: o[i]=sum of P[i,j]*a[I[i,j]]"""
    sh=[1]*a.ndim; sh[ax]=len(I); o=0.
    for j in range(I.shape[1]): o=o+np.take(a,I[:,j],ax)*P[:,j].astype(F4).reshape(sh)
    return o
def agrandit(a,S,ay,ax): I,P=filtre_agrandi(a.shape[ay],S); b=applique(a,I,P,ay); I,P=filtre_agrandi(a.shape[ax],S); return applique(b,I,P,ax)
def lisse(S,ov): w=np.clip(np.minimum(np.arange(S)+.5,S-.5-np.arange(S))/ov,0,1); w=w*w*(3-2*w); return (w[:,None]*w[None]).astype(F4)
