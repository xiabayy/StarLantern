"""Rebuild the small local minimap index using the same tiles as the app.
Run manually with Python in the source directory. No player images are used.
"""
from concurrent.futures import ThreadPoolExecutor
import json,math,time,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/"src") not in sys.path: sys.path.insert(0,str(ROOT/"src"))
import cv2 as cv
import numpy as np
from regions import META,BASE,REALMS,LAYERS
from maptiles import fetch,world_pixel

def tile_keys(mid,atlas,margin=424):
    coords=[(p['x'],p['y']) for p in atlas['rows'] if p['mid']==mid]
    coords.extend((x,y) for m,x,y,*_ in atlas['anchors'] if m==mid)
    w,h=META[mid]['totalSize']
    keys=set()
    for a,b in coords:
        x,y=world_pixel(mid,a,b)
        for j in range(max(0,int((y-margin)//256)),min(h//256,int((y+margin)//256)+1)):
            for i in range(max(0,int((x-margin)//256)),min(w//256,int((x+margin)//256)+1)):
                keys.add((mid,0,i,j))
    return sorted(keys)

def get(key):
    for attempt in range(3):
        try:
            fetch(key)
            return
        except (ValueError,OSError):
            if attempt==2:raise
            time.sleep(1+attempt)

def prepare():
    atlas=json.loads((BASE/'atlas.json').read_bytes())
    with ThreadPoolExecutor(6) as pool:
        for mid in REALMS:
            keys=tile_keys(mid,atlas)+[(mid,'floor',n,0) for m,n in LAYERS if m==mid]
            list(pool.map(get,keys))
            print('ready',mid,len(keys),flush=True)
    return atlas

def source(mid,keys):
    # Preserve pixel centres across XYZ seams. Mask the edges of missing tiles.
    left=min(k[2] for k in keys);top=min(k[3] for k in keys)
    h=(max(k[3] for k in keys)+1-top)*256
    w=(max(k[2] for k in keys)+1-left)*256
    image=np.zeros((h,w),np.uint8)
    mask=np.zeros_like(image)
    for k in keys:
        x=(k[2]-left)*256;y=(k[3]-top)*256
        image[y:y+256,x:x+256]=np.asarray(fetch(k).convert('L'))
        mask[y:y+256,x:x+256]=255
    u,v=META[mid]['origin']
    x0=left*256-u;y0=top*256-v
    return image,cv.erode(mask,np.ones((25,25),np.uint8)),(x0,y0,x0+w,y0+h)

def layer_source(mid,fid):
    info=LAYERS[mid,fid]
    im=fetch((mid,'floor',fid,0))
    opacity=np.asarray(im.getchannel('A'))
    gray=np.asarray(im.convert('L'))
    image=np.rint(60+(gray.astype(np.float32)-60)*opacity/255).astype(np.uint8)
    return image,cv.threshold(opacity,115,255,cv.THRESH_BINARY)[1],info['bounds']

def extract(source,resize=1.):
    image,mask,(x,y,r,b)=source
    if resize!=1:
        image=cv.resize(image,None,fx=resize,fy=resize,interpolation=cv.INTER_CUBIC)
        mask=cv.resize(mask,image.shape[::-1],interpolation=cv.INTER_NEAREST)
    h,w=image.shape
    sift=cv.SIFT_create(contrastThreshold=.012,sigma=1.35,edgeThreshold=12)
    for v in range(0,h,1024):
        for u in range(0,w,1024):
            if not mask[v:v+1024,u:u+1024].any():continue
            a=max(0,u-64);c=max(0,v-64)
            patch=image[c:v+1088,a:u+1088]
            sub=np.zeros_like(patch)
            sub[v-c:v-c+1024,u-a:u-a+1024]=mask[v:v+1024,u:u+1024]
            key,d=sift.detectAndCompute(patch,sub)
            if not key:continue
            xy=np.float32([p.pt for p in key])+.5+[a,c]
            xy=xy*[(r-x)/w,(b-y)/h]+[x,y]
            desc=np.round(np.sqrt(d/np.maximum(d.sum(1,keepdims=True),1))*480).clip(0,255)
            yield np.float32(xy),np.uint8(desc)

def build():
    cv.setNumThreads(3)
    atlas=prepare()
    coords=[];features=[];zones=[]
    def add(mid,fid,images):
        n=0
        for img,zoom in images:
            for xy,d in extract(img,zoom):
                features.append(d)
                coords.append(xy)
                zones.append(np.tile(np.uint16([mid,fid]),(len(xy),1)))
                n+=len(d)
        print('features',mid,fid,n,flush=True)
    for mid in REALMS:
        base=source(mid,tile_keys(mid,atlas))
        add(mid,0,[(base,1.)])
        for m,fid in LAYERS:
            if m!=mid:continue
            layer=layer_source(mid,fid)
            add(mid,fid,[(layer,1.),(layer,1.6)])
    xy=np.concatenate(coords)
    labels=np.concatenate(zones)
    data=np.concatenate(features)
    # The packed database has its own PCA basis, so it works without surface-v1.
    rng=np.random.default_rng(20261228)
    sample=rng.choice(len(data),min(70000,len(data)),replace=False)
    mean,axes=cv.PCACompute(np.float32(data[sample]),mean=None,maxComponents=48)
    z=np.concatenate([cv.PCAProject(np.float32(d),mean,axes) for d in np.array_split(data,12)])
    if abs(xy).max()>=8191:raise ValueError('point outside compact coordinates')
    if set(labels[labels[:,1]==0,0])!=set(REALMS):raise ValueError('missing base map')
    out=BASE/'regions.npz'
    np.savez_compressed(out,xy=np.rint(xy*4).astype(np.int16),labels=labels,mean=mean,axes=axes,
                        z=np.rint(z/2.75).clip(-127,127).astype(np.int8),
                        versions=np.array([META[m]['mapVersion'] for m in REALMS]))
    print('index',len(data),out.stat().st_size)

if __name__=='__main__':build()
