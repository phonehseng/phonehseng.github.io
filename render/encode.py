# turns a rendered png into a webp picture for the page, adding a soft bloom around bright metal. film.py uses the same bloom
# run: python render/encode.py C:/chip-frames/wide/0050.png chip/still-wide.webp 3840 80
import os
import sys

import cv2
import numpy as np


def finish(src, width):
    """the render with its bloom, at the width the page needs"""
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
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def encode(src, dst, width, quality):
    cv2.imwrite(dst, finish(src, width), [cv2.IMWRITE_WEBP_QUALITY, quality])
    return os.path.getsize(dst)


if __name__ == "__main__":
    print(f"{encode(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])) / 1e3:.0f} KB")
