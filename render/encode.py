# turns rendered png frames into the webp frames the page loads, adding a soft bloom around bright metal
# run: python render/encode.py C:/chip-frames/wide chip/wide 2560 55
# or one picture: python render/encode.py C:/chip-frames/wide/0050.png chip/still-wide.webp 3840 80
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np


def encode(job):
    src, dst, width, quality = job
    img = cv2.imread(src).astype(np.float32) / 255
    # only the brightest parts bleed light, so black stays exactly black
    bright = np.clip(img - 0.72, 0, 1) * 1.6
    small = cv2.resize(bright, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    # the glow keeps the same size on the page whatever the render size. 1080 and 900 are the short sides at full scale
    tall = img.shape[0] > img.shape[1]
    size = min(img.shape[:2]) / (900 if tall else 1080)
    halo = cv2.GaussianBlur(small, (0, 0), 5 * size) * 0.5 + cv2.GaussianBlur(small, (0, 0), 22 * size) * 0.5
    halo = cv2.resize(halo, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    halo *= np.array([0.42, 0.72, 1.0])  # blue, green, red: the bloom is warm
    out = 1 - (1 - img) * (1 - np.clip(halo, 0, 1) * 0.55)
    # noise near black costs bytes and shows as a box on the page, so it goes to zero
    out = np.where(out.max(axis=2, keepdims=True) < 0.012, 0, out)
    if img.shape[1] != width:
        out = cv2.resize(out, (width, round(img.shape[0] * width / img.shape[1])), interpolation=cv2.INTER_AREA)
    cv2.imwrite(dst, (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, quality])
    return os.path.getsize(dst)


if __name__ == "__main__":
    src, dst, width, quality = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    if src.endswith(".png"):
        print(f"{encode((src, dst, width, quality)) / 1e3:.0f} KB")
        sys.exit()
    os.makedirs(dst, exist_ok=True)
    # the opening plays by itself and keeps every frame. after it, scrolling looks as smooth with every other one
    names = sorted(n for n in os.listdir(src) if n.endswith(".png") and (int(n[:-4]) <= 50 or int(n[:-4]) % 2 == 0))
    jobs = [(os.path.join(src, n), os.path.join(dst, n[:-4] + ".webp"), width, quality) for n in names]
    with ProcessPoolExecutor(10) as pool:
        sizes = list(pool.map(encode, jobs, chunksize=4))
    print(f"{len(sizes)} frames, {sum(sizes) / 1e6:.1f} MB, largest {max(sizes) / 1e3:.0f} KB")
