"""package: the recipe and our images, no pickle; everything is integer, compressed with LZMA"""
import json,lzma,struct,numpy as np
def _ecrit(o,B):
    if isinstance(o,(np.floating,)): o=float(o)
    if isinstance(o,(np.integer,)): o=int(o)
    if isinstance(o,(np.bool_,)): o=bool(o)
    if isinstance(o,np.ndarray):
        d=o; c='brut'
        if o.dtype==bool: d=np.packbits(o); c='bits'
        elif o.dtype.kind in'iu' and o.ndim==1 and len(o)>64: d=np.diff(o,prepend=o.dtype.type(0)); c='delta'
        elif o.dtype.kind in'iu' and o.ndim==2 and min(o.shape)>=1 and o.shape[0]>64: d=np.diff(o,axis=0,prepend=o[:1]*0); c='delta2'
        b=np.ascontiguousarray(d); b=b.reshape(-1).view(np.uint8).reshape(-1,b.dtype.itemsize).T.tobytes(); B.append(b); return dict(_a=len(B)-1,t=d.dtype.str,s=list(o.shape),c=c)
    if isinstance(o,slice): return dict(_s=[int(o.start),int(o.stop)])
    if isinstance(o,dict): return dict(_d=[[k,_ecrit(v,B)] for k,v in o.items()])
    if isinstance(o,(list,tuple)): return dict(_l=[_ecrit(v,B) for v in o])
    return o
def _lit(o,B):
    if not isinstance(o,dict): return o
    if '_d' in o: return {k:_lit(v,B) for k,v in o['_d']}
    if '_l' in o: l=[_lit(v,B) for v in o['_l']]; return tuple(l) if l and isinstance(l[0],slice) else l
    if '_s' in o: return slice(*o['_s'])
    t=np.dtype(o['t']); b=np.frombuffer(B[o['_a']],np.uint8).reshape(t.itemsize,-1).T.tobytes(); a=np.frombuffer(b,t)
    if o['c']=='bits': return np.unpackbits(a)[:int(np.prod(o['s']))].reshape(o['s']).astype(bool)
    a=a.reshape(o['s'])
    if o['c'][:5]=='delta': a=np.cumsum(a,axis=0,dtype=t)
    return a.copy()
XZ=dict(format=lzma.FORMAT_XZ,check=lzma.CHECK_CRC32,filters=[dict(id=lzma.FILTER_LZMA2,preset=6,dict_size=1<<24,lc=0,lp=0,pb=0)])
def image(p):
    """our images: each channel on its own, difference with the pixel on the left"""
    a=np.moveaxis(p,-1,0); return np.diff(a,axis=2,prepend=np.zeros(a.shape[:2]+(1,),np.uint8)).astype(np.uint8)
def rimage(d): return np.moveaxis(np.cumsum(d,axis=2,dtype=np.uint8),0,-1).copy()
def ecrit(f,o,P):
    B=[]; t=json.dumps(_ecrit(o,B)).encode(); B=[t]+B+[image(p).tobytes() for p in P]; z=[lzma.compress(b,**XZ) for b in B]; h=json.dumps([[len(a) for a in z],[list(p.shape) for p in P]]).encode(); open(f,'wb').write(b'TEX1'+struct.pack('<I',len(h))+h+b''.join(z)); return [len(a) for a in z]
def lit(f):
    b=open(f,'rb').read(); assert b[:4]==b'TEX1'; n,=struct.unpack_from('<I',b,4); L,S=json.loads(b[8:8+n]); at=8+n; B=[]
    for l in L: B.append(lzma.decompress(b[at:at+l])); at+=l
    k=len(B)-len(S); return _lit(json.loads(B[0]),B[1:k]),[rimage(np.frombuffer(q,np.uint8).reshape(s[2],s[0],s[1])) for q,s in zip(B[k:],S)]
