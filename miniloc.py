"""Register a HUD minimap against Teyvat and six separate map coordinate systems."""
import math,os,zipfile
from pathlib import Path
from collections import Counter
from functools import lru_cache
import cv2 as cv
import numpy as np
from regions import BASE,LAYERS,META,REALMS,floor_id,same_zone

ROOT=Path(os.environ['LOCALAPPDATA'])/'QuestLantern'/'surface-v1'
MISS='暂时无法确认地图或楼层。请让左上角小地图完整显示，走到岔路或轮廓清晰处，停下再按 F8。'
@lru_cache(maxsize=1)
def database():
    xy=np.load(ROOT/'xy.npy',mmap_mode='r')
    with np.load(ROOT/'proj.npz') as model:
        mean=model['mean']
        axes=model['axes']
    train=np.load(ROOT/'z.npy',mmap_mode='r')
    fi=cv.flann_Index()
    if len(xy)!=len(train) or not fi.load(train,str(ROOT/'rc.idx')):
        raise ValueError('bad reference')
    return xy,mean,axes,fi,train

@lru_cache(maxsize=1)
def regions_db():
    with np.load(BASE/'regions.npz',allow_pickle=False) as data:
        if data['versions'].tolist()!=[META[m]['mapVersion'] for m in REALMS]:
            raise ValueError('outdated region index')
        xy=data['xy'].astype('f')*.25
        mean,axes=data['mean'],data['axes']
        train=data['z'].astype('f')*2.75
        mids,floors=data['labels'].astype(np.int32).T
    if not len(xy)==len(mids)==len(train):raise ValueError('region size')
    # A map number alone is insufficient. Two floors can even have the same name.
    zones=mids*4096+floors
    flann=cv.flann_Index(train,dict(algorithm=1,trees=4))
    return xy,mean,axes,flann,train,zones

def zone(fix):
    return fix['mid']*4096+floor_id(fix)

def zoom_levels(mid):
    return {40:(51.,102.,153.),37:(55.8,84.,168.)}.get(mid,(58.8,88.4,176.7))

def refine(gray,edge,x,y,r):
    # Fit the ring on the actual captured frame. HUD offsets include window borders.
    yy,xx=np.where(edge>0)
    d=np.hypot(xx-x,yy-y)
    ring=np.abs(d-r)<8
    xx=xx[ring];yy=yy[ring]
    if len(xx)<95:return
    gx=cv.Sobel(gray,cv.CV_32F,1,0)[yy,xx]
    gy=cv.Sobel(gray,cv.CV_32F,0,1)[yy,xx]
    start=(x,y)
    for width in (7,5,4):
        d=np.maximum(1,np.hypot(xx-x,yy-y));ux=(xx-x)/d;uy=(yy-y)/d
        sel=(np.abs(d-r)<width)&(np.abs(ux*gx+uy*gy)>.92*np.hypot(gx,gy))
        if sel.sum()<75:return
        arcs=np.unique(np.floor((np.arctan2(uy[sel],ux[sel])+math.pi)*18/math.pi))
        if len(arcs)<21:return
        A=np.column_stack((ux[sel],uy[sel],np.ones(sel.sum())))
        dx,dy,dr=np.linalg.lstsq(A,d[sel]-r,rcond=None)[0]
        x+=dx;y+=dy;r+=dr
    if math.dist(start,(x,y))>6 or r<65 or r>150:return
    return float(x),float(y),float(r)
def circle(gray):
    # Normalized 1080p HUD. Accept shifted HUD layouts, including letterboxed window capture.
    edges=cv.Canny(gray,40,85)
    if np.count_nonzero(edges)>gray.size*.285:return
    # Radial gradient support works even when downsampling erases part of the ring.
    theta=np.linspace(0,2*math.pi,512,endpoint=False)
    d=np.arange(102,111)[:,None]
    u=np.rint(168+d*np.cos(theta)).astype(int)
    v=np.rint(124+d*np.sin(theta)).astype(int)
    gx=cv.Sobel(gray,cv.CV_32F,1,0)[v,u]
    gy=cv.Sobel(gray,cv.CV_32F,0,1)[v,u]
    hit=(edges[v,u]>0)&(np.abs(gx*np.cos(theta)+gy*np.sin(theta))>np.hypot(gx,gy)*.94)
    coverage,peak=hit.any(0).mean(),hit.mean(1).max()
    if (coverage>.47 and peak>.17) or coverage>.74:
        fitted=refine(gray,edges,167.5,124.5,106.)
        if fitted:return fitted
    cs=cv.HoughCircles(gray,cv.HOUGH_GRADIENT,1,38,param1=91,param2=40,minRadius=70,maxRadius=145)
    if cs is None:
        if peak>.12 and coverage>.22:return refine(gray,edges,167.5,124.5,106.)
        return
    for x,y,r in cs[0,:6]:
        if 96<x<390 and 78<y<220 and -6<y-r<83 and 10<x-r<230:
            fitted=refine(gray,edges,float(x),float(y),float(r))
            if fitted:return fitted

def faint_circle(gray):
    """A low-contrast border on bright terrain, including the larger HUD.
    A guessed ring alone is not evidence that this is a game frame.
    """
    edges=cv.Canny(gray,20,45)
    if np.count_nonzero(edges)>gray.size*.29:return
    angles=np.linspace(0,2*math.pi,512,endpoint=False)
    dx,dy=np.cos(angles),np.sin(angles)
    gx=cv.Sobel(gray,cv.CV_32F,1,0)
    gy=cv.Sobel(gray,cv.CV_32F,0,1)
    def supported(x,y,r):
        fitted=refine(gray,edges,x,y,r)
        if not fitted or abs(fitted[2]-r)>5:return
        cx,cy,rad=fitted
        if cx+rad+5>=gray.shape[1] or cy+rad+5>=gray.shape[0] or min(cx,cy)<rad+5:return
        t=(np.arange(-4,5)+rad)[:,None]
        u=np.rint(cx+t*dx).astype(int);v=np.rint(cy+t*dy).astype(int)
        xg,yg=gx[v,u],gy[v,u]
        hit=(edges[v,u]>0)&(abs(xg*dx+yg*dy)>.94*np.hypot(xg,yg))
        if hit.any(0).mean()>.39 and hit.mean(1).max()>.11:return fitted
    for x,y,r in ((167.5,124.5,106.),(210.,155.,133.)):
        fitted=supported(x,y,r)
        if fitted:return fitted
    cs=cv.HoughCircles(gray,cv.HOUGH_GRADIENT,1,38,param1=60,param2=35,minRadius=90,maxRadius=145)
    if cs is None:return
    for x,y,r in cs[0,:4]:
        if 100<x<390 and 85<y<200 and 5<y-r<60 and 14<x-r<220:
            fitted=supported(float(x),float(y),float(r))
            if fitted:return fitted

def features(gray,cx,cy,radius,resize=1.):
    if resize!=1:
        gray=cv.resize(gray,None,fx=resize,fy=resize,interpolation=cv.INTER_AREA)
    mask=np.zeros_like(gray)
    center=(round(cx*resize),round(cy*resize))
    cv.circle(mask,center,round(radius*resize*.91),255,-1)
    cv.circle(mask,center,round(radius*resize*.15),0,-1)
    kp,d=cv.SIFT_create(contrastThreshold=.012,sigma=1.35,edgeThreshold=12).detectAndCompute(gray,mask)
    if d is None or len(kp)<9:return
    q=(np.float32([p.pt for p in kp])+.5)/resize-.5-np.float32([cx,cy])
    desc=np.round(np.sqrt(d/d.sum(1,keepdims=True))*480).clip(0,255)
    return q,desc

def solve(query,world,radius,minimum=12,*,zones=None,region=8192):
    # Vote in overlapping cells, then verify a similarity transform on distinct pixels.
    grid=np.floor(world/200).astype(np.int64)
    cells=grid[:,0]*4096+grid[:,1]
    # Only vote across neighbours from the same map AND floor. Keep coordinates
    # in their native precision; do not translate them for the similarity fit.
    if zones is not None:cells+=zones.astype(np.int64)<<32
    offsets=(0,1,4096,4097)
    def ordered(values):
        return Counter(np.concatenate([values+o for o in offsets]).tolist())
    votes=ordered(cells)
    cells_to_check=list(votes.most_common(12))
    if zones is not None:
        # Tiny overlays lose global cell votes to densely textured maps. Give
        # the closest descriptor for each query a separate vote, and allow a
        # whole-floor fit for small maps crossing a tile junction.
        first=np.r_[True,np.any(query[1:]!=query[:-1],axis=1)]
        keys=dict.fromkeys([c for c,n in ordered(cells[first]).most_common(10) if n>=4]+
                           [c for c,n in votes.most_common(18)])
        cells_to_check=[(c,votes[c]) for c in keys]
        cells_to_check.extend((None,int(t)) for t,n in Counter(zones.tolist()).most_common() if n>=minimum)
    solutions=[]
    checked=set()
    for cell,count in cells_to_check:
        if cell is None:
            if solutions and max(s[0] for s in solutions)>35:break
            ids=np.flatnonzero(zones==count)
        else:
            if count<8:continue
            ids=np.flatnonzero((cells==cell)|(cells==cell-1)|(cells==cell-4096)|(cells==cell-4097))
        if zones is not None:
            fingerprint=ids.tobytes()
            if fingerprint in checked:continue
            checked.add(fingerprint)
        tag=region if zones is None else int(zones[ids[0]])
        mid,fid=divmod(tag,4096)
        a=query[ids]; b=world[ids]
        M,inl=cv.estimateAffinePartial2D(a,b,ransacReprojThreshold=2.4,maxIters=900 if cell is None else 350,confidence=.999,refineIters=8)
        if M is None:continue
        scale=np.linalg.norm(M[:,0])
        if not 34<scale*radius<225:continue
        selected=np.flatnonzero((inl[:,0]!=0) & (np.linalg.norm(a@M[:,:2].T+M[:,2]-b,axis=1)<min(2.6,scale*2.7)))
        if len(selected)<minimum:continue
        hits=np.unique(np.round(a[selected]/4),axis=0)*4
        if len(hits)<minimum:continue
        spread=np.linalg.eigvalsh(np.cov(hits.T))
        # On narrow islands most terrain can be on one side. Require strong
        # support, an appropriate zoom and a broad hull before accepting this.
        level_error=min(abs(scale*radius/z-1) for z in zoom_levels(mid))
        island=mid!=2 and len(hits)>=14 and level_error<.095
        if spread[0]<(radius*(.075 if island else .115))**2 or spread[1]<(radius*.22)**2:continue
        # Require geographically distinct observations on both axes. Avoid a match
        # produced by just one icon or a repeated structure at the edge of the HUD.
        polygon=cv.convexHull(hits.astype(np.float32))
        cutoff=.30 if island and len(hits)>=28 else (.19 if island else .065)
        if cv.pointPolygonTest(polygon,(0.,0.),True)<-radius*cutoff:continue
        if cv.contourArea(polygon)<radius*radius*(.26 if island and cutoff>.19 else .22):continue
        a1=a[selected];b1=b[selected]
        P=np.column_stack((a1,np.ones(len(a1))))
        raw=np.linalg.lstsq(P,b1,rcond=None)[0]
        sv=np.linalg.svd(raw[:2],compute_uv=False)
        if sv[1]<=0 or sv[0]/sv[1]>1.1:continue
        residual=np.linalg.norm(a1@M[:,:2].T+M[:,2]-b1,axis=1)
        if np.median(residual)>min(1.45,scale*1.55):continue
        if len(hits)<22 and level_error>.16:continue
        solutions.append((len(hits),M,tag))
        if len(hits)>35 and zones is None:break
    if not solutions:return
    n,M,tag=max(solutions,key=lambda v:v[0])
    mid,fid=divmod(tag,4096)
    ambiguous=False
    for k,A,other in solutions:
        if k<n*.72:continue
        if mid!=other//4096 or np.linalg.norm(A[:,2]-M[:,2])>10:return
        if other!=tag:ambiguous=True
    if fid and (mid,fid) not in LAYERS:return
    return dict(x=float(M[0,2]),y=float(M[1,2]),radius=float(radius*np.linalg.norm(M[:,0])),
                angle=math.atan2(M[1,0],M[0,0]),inliers=n,mid=mid,floor_id=fid,
                floor=LAYERS[mid,fid]['floor'] if fid else '',ambiguous=ambiguous)
class LocalIndex:
    """Per-tracker spatial cache. Never reuse an overlapping map's neighbourhood."""
    def __init__(self):
        self.clear()
    def clear(self):
        self.center=None
        self.region=None
        self.tree=self.points=None
    def around(self,previous,xy,train,zones=None):
        x,y=previous['x'],previous['y']
        tag=zone(previous)
        if self.region==tag and self.center and math.dist(self.center,(x,y))<92:return self.tree is not None
        self.clear()
        self.center=(x,y)
        self.region=tag
        mask=(np.abs(xy[:,0]-x)<345)&(np.abs(xy[:,1]-y)<345)
        if zones is not None:mask&=zones==tag
        ids=np.flatnonzero(mask)
        if len(ids)<60:return False
        self.points=xy[ids]
        self.tree=cv.flann_Index(train[ids],dict(algorithm=1,trees=2))
        return True
    def match(self,q,u,r,previous):
        idx,_=self.tree.knnSearch(u,3,params={'checks':52})
        found=solve(np.repeat(q,3,axis=0),self.points[idx.ravel()],r,8,region=self.region)
        if found and math.hypot(found['x']-previous['x'],found['y']-previous['y'])<65:
            return dict(found,search='nearby')

def register(gray,roi,local=None,previous=None):
    cx,cy,r=roi
    refs={}
    errors=[]
    def reference(extra):
        if extra not in refs:
            try:refs[extra]=regions_db() if extra else (*database(),None)
            except (ValueError,cv.error,OSError,KeyError,EOFError,zipfile.BadZipFile):
                errors.append('六图定位包' if extra else '提瓦特 surface-v1')
                refs[extra]=None
        return refs[extra]
    pending=[]
    preferred=bool(previous and previous.get('mid') in REALMS)
    for resize in (1.,.60):
        data=features(gray,cx,cy,r,resize)
        if data is None:continue
        q,d=data
        candidates=[]
        for extra in (preferred,not preferred):
            ref=reference(extra)
            if not ref:continue
            xy,mean,axes,fi,train,zones=ref
            u=cv.PCAProject(d,mean,axes)
            if local and previous and extra==preferred and local.around(previous,xy,train,zones):
                result=local.match(q,u,r,previous)
                if result:return result
            n=6 if extra else 5
            idx,_=fi.knnSearch(u,n,params={'checks':144 if extra else 112})
            indices=idx.ravel()
            result=solve(np.repeat(q,n,axis=0),xy[indices],r,10 if extra else 12,
                         zones=zones[indices] if extra else None)
            if result:
                candidates.append(result)
                if result['inliers']>=30:break
            if len(q)>=10:pending.append((q,u,ref))
        if candidates:
            best=max(candidates,key=lambda x:x['inliers'])
            if any(v['mid']!=best['mid'] and v['inliers']>=best['inliers']*.72 for v in candidates):return
            return dict(best,search='global')
    # A broader second pass recovers sparse rotating city HUDs. Keep the same
    # geometric checks, count unique locations and require another live frame.
    for q,u,(xy,_,_,fi,_,zones) in pending:
        idx,_=fi.knnSearch(u,8,params={'checks':256})
        result=solve(np.repeat(q,8,axis=0),xy[idx.ravel()],r,9 if zones is not None else 12,
                     zones=zones[idx.ravel()] if zones is not None else None)
        if result:return dict(result,search='wide')
    if errors:return {'error':'无法读取'+'、'.join(errors)+'。请检查本地定位文件。'}
def agreed(first,second):
    if not first or not second or 'x' not in first or 'x' not in second:return False
    if not same_zone(first,second):return False
    return math.hypot(first['x']-second['x'],first['y']-second['y'])<=min(22,first['radius']*.24)
def find(im,local=None,previous=None):
    w,h=im.size
    scale=min(w/1920,h/1080)
    if w<640 or h<360 or w/h<1.17 or w/h>3.6:return
    b=im.crop((0,0,round(500*scale),round(385*scale)))
    g=cv.cvtColor(np.asarray(b),cv.COLOR_RGB2GRAY)
    gray=cv.resize(g,(500,385),interpolation=cv.INTER_AREA if scale>1 else cv.INTER_LINEAR)
    roi=circle(gray)
    weak=not roi
    if weak:roi=faint_circle(gray)
    if not roi:return
    try:
        result=register(gray,roi,local,previous)
        if weak and not result:return
        return result or {'error':MISS}
    except (ValueError,cv.error,OSError):
        return {'error':'小地图匹配失败，请检查本地定位文件，或等画面稳定后重试。'}

