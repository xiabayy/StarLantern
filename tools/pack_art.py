"""Compile transparent UI thumbnails into a single offline lookup file."""
from pathlib import Path
from collections import defaultdict
SRC=Path(__file__).resolve().parents[1]/'src'
from PIL import Image
import json,hashlib,io,zipfile,sys

def build(folder):
    links=json.loads((folder/'links.json').read_bytes())
    for extra in sorted(folder.glob('supplement*.json')):links.update(json.loads(extra.read_bytes()))
    sources={}
    seen=defaultdict(list)
    with zipfile.ZipFile(SRC/'art.pack','w') as out:
        for key,val in links.items():
            if not val:
                print('no icon',key)
                continue
            file,url=val
            data=(folder/file).read_bytes()
            digest=hashlib.sha256(data).hexdigest()
            if digest.startswith('ae5d4d9be2e3ee89'):raise ValueError(key)
            if digest not in seen:
                with Image.open(io.BytesIO(data)) as src:
                    icon=src.convert('RGBA')
                    if not icon.getbbox():raise ValueError(key)
                    icon.thumbnail((160,160),Image.Resampling.LANCZOS)
                    buf=io.BytesIO()
                    icon.save(buf,'WEBP',quality=91,method=4)
                    out.writestr(digest,buf.getvalue())
            seen[digest].append(key)
            sources[key]=[digest,url]
        out.writestr('index.json',json.dumps(sources,ensure_ascii=False).encode(),compress_type=zipfile.ZIP_DEFLATED)
    print(len(sources),'indexed images',len(seen),'unique')
    print('shared:',[names for names in seen.values() if len(names)>1][:20])
if __name__=='__main__':build(Path(sys.argv[1]))
