"""turns the rendered chip frames into the looping video at the top of the home page

a video keeps moving while someone scrolls, which pictures drawn by a script do not on phones

python render/film.py C:/chip-frames/intro-wide chip/open-wide.mp4 2560 28
the numbers are the width in pixels and the quality, where lower is better
"""
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from encode import finish

REST, LAST = 50, 202    # the frames where the chip is closed, and where its layers hang open
RATE = 60               # pictures a second in the video
MOVE = 5.4              # seconds to open, and again to close
CLOSED, OPEN = 1.3, 1.2 # seconds it waits. CLOSED counts twice, at the start and the end of the loop


def ease(x):
    return x * x * (3 - 2 * x)


def order():
    """the frame to show at each moment of one loop, which starts and ends on the closed chip"""
    steps = round(MOVE * RATE)
    opening = [round(REST + (LAST - REST) * ease(i / steps)) for i in range(steps)]
    closed = [REST] * round(CLOSED * RATE)
    return closed + opening + [LAST] * round(OPEN * RATE) + opening[::-1] + closed


def main():
    folder, out, width, quality = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4]

    names = [str(folder / f'{i:04d}.png') for i in range(REST, LAST + 1)]
    with ProcessPoolExecutor(8) as pool:
        pictures = list(pool.map(finish, names, [width] * len(names)))
    height = pictures[0].shape[0]
    encoder = subprocess.Popen([
        'ffmpeg', '-y', '-loglevel', 'error',
        '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{width}x{height}', '-r', str(RATE), '-i', '-',
        # say which colours these are, or browsers guess and the gold shifts
        '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
        '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
        # aq-mode 3 spends more on dark areas, where banding would show
        '-c:v', 'libx264', '-preset', 'slow', '-crf', quality, '-x264-params', 'aq-mode=3',
        '-movflags', '+faststart', out,
    ], stdin=subprocess.PIPE)
    for i in order():
        encoder.stdin.write(pictures[i - REST].tobytes())
    encoder.stdin.close()
    if encoder.wait():
        sys.exit('ffmpeg failed')
    print(f'{out}: {len(order()) / RATE:.1f} seconds, {Path(out).stat().st_size / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
