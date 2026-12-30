"""生成 docs/fox 下的狐狸动作动图（由 foxart.py 逐帧绘制）。

用法（在仓库根目录）：
    python docs/fox/build_assets.py
需要 Pillow；不需要 Tk，也不依赖 Windows。
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
import foxart  # noqa: E402
from PIL import Image  # noqa: E402

OUT = Path(__file__).resolve().parent
COATS = ('snow', 'ember')
SIZE = 150  # 展示用尺寸，桌面程序里仍是 200×200 实时绘制

# (文件名, 动作, 时长秒, 帧率)；None 表示循环定长帧
ACTIONS = [
    ('idle', 'idle', None, 12, 58),
    ('wave', 'wave', 1.55, 24, None),
    ('pat', 'pat', 1.65, 24, None),
    ('eat', 'eat', 2.7, 20, None),
    ('tickle', 'tickle', 1.3, 24, None),
    ('hop', 'hop', 1.05, 24, None),
    ('land', 'land', 0.62, 24, None),
    ('sleep', 'sleep', None, 7, 34),
    ('drag', 'drag', None, 12, 12),
]


def frames_for(coat, act, secs, fps, count):
    n = count if count else max(2, int(round(secs * fps)))
    amount = 1.0
    for k in range(n):
        t = k / fps
        yield foxart.frame(coat, act, t, (0, 0), amount).resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def main():
    for coat in COATS:
        still = foxart.frame(coat, 'idle', 0.0, (0, 0), 1).resize((SIZE, SIZE), Image.Resampling.LANCZOS)
        still.save(OUT / f'{coat}-idle-still.png', optimize=True)
        for name, act, secs, fps, count in ACTIONS:
            frames = list(frames_for(coat, act, secs, fps, count))
            dst = OUT / f'{coat}-{name}.webp'
            frames[0].save(dst, save_all=True, append_images=frames[1:],
                           duration=round(1000 / fps), loop=0,
                           quality=74, alpha_quality=60, method=4, minimize_size=True)
            yield coat, name, dst.stat().st_size, len(frames)


if __name__ == '__main__':
    total = 0
    for coat, name, size, n in main():
        total += size
        print(f'{coat}-{name}.webp  {size/1024:.1f} KB  {n} frames')
    print(f'total {total/1024:.0f} KB')
