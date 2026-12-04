# -*- coding: utf-8 -*-
"""
Turns the PlayStation controller picture (package/playstation/source/ps_controller.jpg) into the
two textures used by the "Gamepad Setup" screen, in the same style as the original ones:
  Options_Texture_01.dds  silhouette: semi-transparent green fill
  Options_Texture_02.dds  line art (buttons, outlines, sticks)

Usage:
  1) powershell -File tools/jpg_to_raw.ps1 -SourcePath package/playstation/source/ps_controller.jpg -OutputPath <tmp>/controller
  2) python -I tools/ps_controller_image.py <tmp>/controller package/playstation

Where the picture goes in the menu (scale and center) is set in ps_menu.py. The label lines use
the same placement, so every line ends on its button.
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ps_menu  # noqa: E402
from dds_texture import save_dds_dxt5  # noqa: E402

SIZE = 256
COLOR = (74, 161, 131)        # color of the original menu textures
SILHOUETTE_ALPHA = 65         # opacity of the original fill
# Brightness (green channel) in the picture: background ~31, controller fill ~62, lines ~200
BACKGROUND, FILL, LINE = 34, 60, 200
SUB = 4                       # samples per side inside each texture pixel


def save_png(path, w, h, rgba):
    rows = b''.join(b'\x00' + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


def main():
    base, out_dir = sys.argv[1], sys.argv[2]
    with open(base + '.txt') as f:
        w, h = map(int, f.read().split())
    with open(base + '.rgb', 'rb') as f:
        px = f.read()

    def green(x, y):
        # bilinear interpolation of the green channel
        if x < 0 or y < 0 or x >= w - 1 or y >= h - 1:
            return 31.0
        x0, y0 = int(x), int(y)
        fx, fy = x - x0, y - y0
        o = (y0 * w + x0) * 3 + 1
        a, b = px[o], px[o + 3]
        c, d = px[o + w * 3], px[o + w * 3 + 3]
        return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

    X0, Y0, W, H = ps_menu.IMAGE_RECT
    silhouette = bytearray(SIZE * SIZE * 4)
    lines = bytearray(SIZE * SIZE * 4)
    for v in range(SIZE):
        for u in range(SIZE):
            af = al = 0.0
            for sy in range(SUB):
                for sx in range(SUB):
                    mx = X0 + (u + (sx + 0.5) / SUB) / SIZE * W
                    my = Y0 + (v + (sy + 0.5) / SUB) / SIZE * H
                    ix, iy = ps_menu.menu_to_image(mx, my)
                    g = green(ix, iy)
                    af += min(max((g - BACKGROUND) / (FILL - BACKGROUND), 0.0), 1.0)
                    al += min(max((g - (FILL + 10)) / (LINE - FILL - 10), 0.0), 1.0)
            n = SUB * SUB
            o = (v * SIZE + u) * 4
            silhouette[o:o + 4] = bytes((*COLOR, int(round(SILHOUETTE_ALPHA * af / n))))
            lines[o:o + 4] = bytes((*COLOR, int(round(255 * al / n))))
    os.makedirs(out_dir, exist_ok=True)
    save_dds_dxt5(os.path.join(out_dir, 'Options_Texture_01.dds'), bytes(silhouette))
    save_dds_dxt5(os.path.join(out_dir, 'Options_Texture_02.dds'), bytes(lines))
    # preview of both layers together over the menu background
    preview = bytearray(SIZE * SIZE * 4)
    for i in range(SIZE * SIZE):
        bg = (24, 30, 26)
        a1, a2 = silhouette[i * 4 + 3] / 255, lines[i * 4 + 3] / 255
        c = [bg[k] * (1 - a1) + COLOR[k] * a1 for k in range(3)]
        c = [c[k] * (1 - a2) + COLOR[k] * a2 for k in range(3)]
        preview[i * 4:i * 4 + 4] = bytes((int(c[0]), int(c[1]), int(c[2]), 255))
    save_png(os.path.join(out_dir, 'texture_preview.png'), SIZE, SIZE, bytes(preview))
    print('  textures written to %s' % out_dir)


if __name__ == '__main__':
    main()
