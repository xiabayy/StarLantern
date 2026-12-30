"""Local OCR, restricted to the bottom-right HUD. Never submit an OCR guess."""
import re,unicodedata
from collections import Counter

def corner(im):
    w,h=im.size
    return im.crop((max(0,w-min(round(w*.31),round(h*.48))),max(0,h-round(h*.105)),w,h)).convert('RGB')

def candidate(text):
    s=re.sub(r'\s+','',unicodedata.normalize('NFKC',text)).upper()
    m=re.fullmatch(r'UID[:：·.]?([1-9][0-9]{8,9})',s)
    return m[1] if m else None

def extract(rows):
    keys=set()
    parts=[]
    for box,text,score in rows or ():
        if float(score)<.8:continue
        k=candidate(text)
        if k:keys.add(k)
        parts.append((min(x for x,y in box),sum(y for x,y in box)/4,text))
    parts.sort()
    for (x,y,a),(u,v,b) in zip(parts,parts[1:]):
        if abs(y-v)<14 and re.fullmatch(r'\s*UID\s*[:：]?\s*',a,re.I):
            k=candidate(a+b)
            if k:keys.add(k)
    return keys

def line_guess(rgb):
    # Group light glyphs of similar height and baseline, recognize each whole line in one batch.
    import cv2,numpy as np,vision
    h,w=rgb.shape[:2]
    lum=np.min(rgb,axis=2)
    batch=[]
    for cutoff in (180,140,215):
        mask=(lum>=cutoff).astype(np.uint8)
        comps=cv2.connectedComponentsWithStats(mask)[2][1:]
        glyphs=[(int(x),int(y),int(a),int(b)) for x,y,a,b,area in comps if .057*h<=b<=.26*h and 1<a<=b*1.45 and area>=6]
        for x,y,a,b in sorted(glyphs,key=lambda v:-v[0]):
            line=[r for r in glyphs if abs((r[1]+r[3])-(y+b))<=max(2,.21*b) and .72*b<=r[3]<=1.3*b]
            if not 11<=len(line)<=15:continue
            l=min(r[0] for r in line);r=max(r[0]+r[2] for r in line)
            t=min(r[1] for r in line);d=max(r[1]+r[3] for r in line)
            if not 6.5<(r-l)/(d-t)<15 or r<w*.55:continue
            pad=max(2,round(.18*b))
            region=np.s_[max(0,t-pad):d+pad,max(0,l-pad):r+pad]
            for source in (255-lum,(1-mask)*255):
                pic=cv2.resize(source[region],None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
                batch.append(cv2.cvtColor(pic,cv2.COLOR_GRAY2BGR))
            break
    hits=Counter()
    if batch:
        rec,_=vision.reader().text_recognizer(batch)
        for text,prob in rec:
            k=candidate(text)
            if k and float(prob)>=.86:hits[k]+=1
    return hits

def identify(crop):
    import cv2,numpy as np,vision
    if crop.height<20 or crop.width<80:return None
    raw=np.array(crop)
    results=line_guess(raw)
    if len(results)>1:return None
    if results and max(results.values())>=2:return next(iter(results))
    scale=min(5.,max(1.,240/crop.height))
    rgb=cv2.resize(raw,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    # White glyphs usually have a dark outline. Keep both polarities for bright scenes.
    lights=np.min(rgb,axis=2)
    variants=[cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR),255-gray,
              np.where(lights>190,0,255).astype(np.uint8),np.where(lights>145,0,255).astype(np.uint8)]
    for image in variants:
        if image.ndim==2:image=cv2.cvtColor(image,cv2.COLOR_GRAY2BGR)
        rows,_=vision.reader()(image,use_cls=False)
        results.update(extract(rows))
        if len(results)>1:return None
        if results and max(results.values())>=2:return next(iter(results))
    return None

def capture(h):
    from pipeline import Frame
    import shot
    if shot.target()!=h:return None
    region=corner(Frame.read(h,None,False).image)
    if shot.target()!=h:return None
    return identify(region)
