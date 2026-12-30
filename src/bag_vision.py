"""Read only visible inventory cards. Coordinates refer to normalized client pixels."""
import re,unicodedata
from dataclasses import dataclass
from functools import lru_cache
from PIL import Image
import numpy as np
import cv2 as cv
import artwork,stock

class NotBag(ValueError):pass

def normalize(im):
    a=np.asarray(im)
    h,w=a.shape[:2]
    if not (1.28<=w/h<=2.65 and h>=540):raise NotBag('分辨率不适配，请试试 16:9 窗口模式。')
    scale=max(1920/w,1080/h)
    return cv.resize(a,(round(w*scale),round(h*scale)),interpolation=cv.INTER_LINEAR)

def header(img):
    # Fit an evenly spaced strip to the light tab glyphs. Reject ambiguous rows.
    w=img.shape[1];center=w//2
    a=img[10:99,center-545:center+545]
    lum=np.min(a,axis=2)
    best=None
    for v in (183,142,212):
        binary=(lum>v).astype(np.uint8)
        cols=(binary.sum(0)>5).astype(np.uint8)
        spans=cv.morphologyEx(cols[None,:],cv.MORPH_CLOSE,np.ones((1,12),np.uint8))[0]
        edges=np.flatnonzero(np.diff(np.r_[0,spans,0]))
        bars=[]
        for x,y in edges.reshape(-1,2):
            if not 19<=y-x<=85:continue
            ys=np.where(binary[:,x:y])[0]
            if len(ys)<200 or np.ptp(ys)<20:continue
            bars.append(((x+y)//2+center-545,int(np.median(ys))+10,len(ys)))
        for i in range(len(bars)-8):
            row=np.array(bars[i:i+9])
            pitch=float(np.median(np.diff(row[:,0])))
            if not 66<=pitch<=124 or np.ptp(row[:,1])>23:continue
            err=np.max(np.abs(np.diff(row[:,0])-pitch))
            if err>15 or abs(row[4,0]-center)>pitch*.44:continue
            score=err+abs(row[4,0]-center)*.2
            if best is None or score<best[0]:best=(score,row)
    # The two target tabs are in the first five positions. A clipped right half
    # (e.g. a counter overlay) must not prevent switching between those two.
        for j in range(len(bars)-4):
            left=np.array(bars[j:j+5])
            step=np.diff(left[:,0])
            if abs(left[4,0]-center)>9 or np.max(abs(step-96))>7 or np.ptp(left[:,1])>18:continue
            if not 33<=np.median(left[:,1])<=62:continue
            # Keep the shape stable between partial and unobstructed captures.
            if best is None:best=(1000,left)
    return best[1][:5] if best else None

def heading(img):
    import vision
    # Restrict recognition to the upper-left breadcrumb, never an arbitrary desktop.
    roi=img[0:107,0:510]
    text=''.join(vision.ocr(Image.fromarray(roi)))
    text=re.sub(r'\s+','',text)
    for i,words in enumerate([('武器',),('圣遗物',),('养成道具','角色养成','培养道具','养成素材'),('食物','料理'),('材料',),('小道具',),('任务',),('贵重道具',),('摆设',)]):
        if any(s in text for s in words):return i
    return -1 if '背包' in text else None

def cards(img):
    # Locate the pale count strips separately from the icon; ignore partial rows.
    h,w=img.shape[:2]
    y0=102
    a=img[y0:h-113,:int(w*.684)]
    low=a.min(2)
    mask=((low>=185)&((a.max(2)-low)<52)).astype(np.uint8)
    mask=cv.morphologyEx(mask,cv.MORPH_OPEN,np.ones((3,14),np.uint8))
    mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((5,21),np.uint8))
    boxes=[]
    for x,y,b,d,area in cv.connectedComponentsWithStats(mask)[2][1:]:
        if not (99<=b<=146 and 17<=d<=39 and area>b*d*.54):continue
        # Infer the exact horizontal extent on a strip edge (digits interrupt the centre).
        bottom=int(y+d+y0)
        side=round(min(132,max(120,b)))
        top=bottom-round(side*1.22)
        if top<y0-4 or x<28:continue
        boxes.append((int(x+(b-side)//2),top,side,bottom-top))
    # Outer contour is a fallback for high-contrast themes and highlighted cards.
    gray=cv.cvtColor(a,cv.COLOR_RGB2GRAY)
    edges=cv.Canny(gray,34,86)
    edges=cv.morphologyEx(edges,cv.MORPH_CLOSE,np.ones((4,4),np.uint8))
    for c in cv.findContours(edges,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0]:
        x,y,b,d=cv.boundingRect(c)
        if not (108<=b<=140 and 138<=d<=169 and .76<b/d<.87 and x>28):continue
        if np.mean(low[y+int(d*.85):y+int(d*.96),x+8:x+b-8]>175)<.48:continue
        if not any(abs(x-i)<32 and abs(y+y0-j)<30 for i,j,_,_ in boxes):boxes.append((x,y+y0,b,d))
    good=[]
    for r in sorted(boxes,key=lambda r:r[0]):
        x,y,b,d=r
        same=[u for u,v,_,_ in boxes if abs(v-y)<12]
        if len(same)<2 and not any(abs(x-u)<10 and abs(y-v)>125 for u,v,_,_ in boxes):continue
        if not any(abs(x-u)<54 and abs(y-v)<60 for u,v,_,_ in good):good.append(r)
    return sorted(good,key=lambda r:(r[1]//16,r[0]))

def signature(img):
    h,w=img.shape[:2]
    return cv.resize(cv.cvtColor(img[120:h-145,100:int(w*.651)],cv.COLOR_RGB2GRAY),(150,96),interpolation=cv.INTER_AREA)

def difference(a,b):return float(cv.absdiff(a,b).mean())

def token(pic):
    # Edges plus local colour differences are insensitive to the rarity background.
    a=cv.resize(pic,(22,22),interpolation=cv.INTER_AREA).astype(np.float32)
    y=cv.cvtColor(a,cv.COLOR_RGB2GRAY)
    g=cv.GaussianBlur(a,(0,0),2.2)
    edges=[cv.Sobel(y,cv.CV_32F,i,1-i,ksize=3)*.13 for i in (0,1)]
    m=np.dstack([a-g,*edges])
    m[17:]=0
    m[:4,16:]=0
    f=m.ravel()
    return f/max(1.,np.linalg.norm(f))

@lru_cache(1)
def templates():
    names=[];features=[]
    for name in stock.names():
        if name=='摩拉' or name not in artwork.INDEX:continue
        icon=artwork.thumb(name,150)
        if icon is None:continue
        a=np.asarray(icon)
        names.append(name)
        for ratio in (.58,.72,.86,.98):
            size=round(100*ratio)
            k=size/max(a.shape[:2])
            im=cv.resize(a,(round(a.shape[1]*k),round(a.shape[0]*k)),interpolation=cv.INTER_AREA)
            h,w=im.shape[:2];alpha=im[:,:,3:4].astype(np.float32)/255
            base=np.full((100,100,3),131,np.uint8)
            x=(100-w)//2;y=(100-h)//2
            base[y:y+h,x:x+w]=im[:,:,:3]*alpha+131*(1-alpha)
            features.append(token(base))
    return names,np.stack(features)

@lru_cache(1024)
def sprite(name):
    return np.asarray(artwork.thumb(name,150)).astype(np.float32)

def refine(p,name):
    # Align individual near-neighbours at higher resolution, including emblems on books.
    a=sprite(name)
    bg=np.median(p[:10,:12],axis=(0,1))
    mix=a[:,:,:3]*(a[:,:,3:]/255)+bg*(1-a[:,:,3:]/255)
    frame=cv.resize(p,(54,54)).astype(np.float32)
    frame[46:]=bg
    frame[:8,38:]=bg
    frame=cv.copyMakeBorder(frame,4,4,4,4,cv.BORDER_REPLICATE)
    best=0.
    for side in range(27,56,3):
        k=side/max(a.shape[:2])
        patch=cv.resize(mix.astype(np.float32),None,fx=k,fy=k,interpolation=cv.INTER_AREA)
        corr=cv.matchTemplate(frame,patch,cv.TM_CCOEFF_NORMED)
        y,x=np.unravel_index(corr.argmax(),corr.shape)
        if abs(y+patch.shape[0]/2-31)>8 or abs(x+patch.shape[1]/2-31)>8:continue
        best=max(best,float(corr[y,x]))
    return best

def match(pics):
    if not pics:return []
    names,ref=templates()
    queries=[]
    for p in pics:
        a=cv.resize(p,(100,100))
        b=cv.copyMakeBorder(a,6,6,6,6,cv.BORDER_REPLICATE)
        for dx,dy in [(0,0),(0,-4),(0,4),(-4,0),(4,0),(-3,-3),(3,3),(3,-3),(-3,3)]:
            queries.append(token(b[6+dy:106+dy,6+dx:106+dx]))
    scores=(np.stack(queries)@ref.T).reshape(len(pics),9,len(names),4).max(axis=(1,3))
    hits=[]
    for p,row in zip(pics,scores):
        rank=np.argsort(row)
        i,j=rank[-2:]
        if row[j]>.27 and row[j]-row[i]<.11:
            candidates=sorted((.3*float(row[k])+.7*refine(p,names[k]),names[k]) for k in rank[-6:])
            score,name=candidates[-1]
            hits.append((name,score,score-candidates[-2][0]))
        else:hits.append((names[j],float(row[j]),float(row[j]-row[i])))
    return hits

def quantities(strips):
    import vision
    if not strips:return []
    batch=[];digits=[]
    for pic in strips:
        gray=cv.cvtColor(pic,cv.COLOR_RGB2GRAY)
        mask=(gray<164).astype(np.uint8)
        pts=[(x,y,w,h) for x,y,w,h,s in cv.connectedComponentsWithStats(mask)[2][1:]
             if 8<=h<=24 and 2<=w<=26 and y+h>=12 and s>=12]
        digits.append(len(pts))
        if pts:
            l=min(p[0] for p in pts);r=max(p[0]+p[2] for p in pts)
            gray=gray[:,max(0,l-4):r+4]
        up=cv.resize(gray,None,fx=3,fy=3,interpolation=cv.INTER_CUBIC)
        for channel in (up,cv.threshold(up,0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)[1]):
            batch.append(cv.cvtColor(cv.copyMakeBorder(channel,5,5,10,10,cv.BORDER_CONSTANT,value=255),cv.COLOR_GRAY2BGR))
    results,_=vision.reader().text_recognizer(batch)
    out=[]
    for i,n in enumerate(digits):
        guesses=[]
        for text,confidence in results[i*2:i*2+2]:
            text=unicodedata.normalize('NFKC',text).strip().replace(',','').replace('，','')
            if re.fullmatch(r'[1-9][0-9]{0,6}',text) and confidence>=.1:
                guesses.append((int(text),float(confidence),len(text)))
        if not guesses or len({x[0] for x in guesses})!=1:out.append((None,False));continue
        v,score,length=max(guesses,key=lambda x:x[1])
        out.append((v,score>=.90*length/(length+1) and n==length and len(guesses)==2))
    return out

@dataclass
class Hit:
    name:str
    value:int|None
    sure:bool
    score:float
    tile:object
    conflict:bool=False

def page(img,boxes):
    cells=[cv.resize(img[y:y+h,x:x+w],(125,153),interpolation=cv.INTER_AREA) for x,y,w,h in boxes]
    if not cells:return [],0
    pics=[p[:125] for p in cells]
    labels=match(pics)
    dist=errors(pics)
    names=templates()[0]
    candidates=[]
    for pic,(name,s,diff),row in zip(cells,labels,dist):
        err=row[names.index(name)]
        if s>=.43 and diff>=.006 and (err<=31 or (s>=.73 and err<=42)):
            candidates.append((pic,name,s,diff))
    numbers=quantities([p[127:151,6:119] for p,*_ in candidates])
    out=[]
    for (pic,name,score,margin),(n,ok) in zip(candidates,numbers):
        out.append(Hit(name,n,ok and score>=.58 and margin>=.065,score,pic))
    return out,len(cells)-len(out)

def combine(results,hits):
    for hit in hits:
        old=results.get(hit.name)
        if old and old.conflict:continue
        if old and None not in (hit.value,old.value) and hit.value!=old.value:
            old.sure=False;old.conflict=True
        elif not old or (hit.value is not None and (old.value is None or (hit.sure,hit.score)>(old.sure,old.score))):
            results[hit.name]=hit

@lru_cache(1)
def pigments():
    colors=[];mask=[]
    for name in templates()[0]:
        a=sprite(name)
        for side in (15,18,21,24,27,30,33):
            k=side/max(a.shape[:2])
            im=cv.resize(a,None,fx=k,fy=k,interpolation=cv.INTER_AREA)
            h,w=im.shape[:2];x=(36-w)//2;y=(36-h)//2
            data=np.zeros((36,36,4),np.float32)
            data[y:y+h,x:x+w]=im
            data[29:]=0
            data[:7,27:]=0
            m=(data[:,:,3]>205).astype(np.float32).ravel()
            mask.append(m/max(1,m.sum()))
            colors.append(data[:,:,:3].reshape(-1,3))
    m=np.stack(mask)
    a=np.stack(colors)
    return m,(m[:,:,None]*a).reshape(len(a),-1),((a*a).sum(2)*m).sum(1)
def errors(pics):
    m,a,base=pigments()
    q=[]
    for pic in pics:
        b=cv.copyMakeBorder(cv.resize(pic,(32,32),interpolation=cv.INTER_AREA),4,4,4,4,cv.BORDER_REPLICATE)
        for y in (0,2,4):
            for x in (0,2,4):q.append(b[y:y+36,x:x+36])
    q=np.stack(q).astype(np.float32).reshape(len(q),-1,3)
    s=(q*q).sum(2)@m.T-2*(q.reshape(len(q),-1)@a.T)+base
    return np.sqrt(np.maximum(0,s.reshape(len(pics),9,-1,7).min(axis=(1,3)))/3)
