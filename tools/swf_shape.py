# -*- coding: utf-8 -*-
"""
Bare-bones reading and writing of Flash files (.swf and Scaleform .gfx) for the mod: walk the
tags, decode a shape (DefineShape) into outlines and encode it back, and replace a tag in the file.
"""
import struct
import zlib


class BitReader:
    def __init__(self, data, pos=0):
        self.d = data
        self.p = pos * 8

    def align(self):
        self.p = (self.p + 7) & ~7

    def u(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | ((self.d[self.p >> 3] >> (7 - (self.p & 7))) & 1)
            self.p += 1
        return v

    def s(self, n):
        v = self.u(n)
        return v - (1 << n) if n and (v >> (n - 1)) else v

    def byte(self):
        self.align()
        v = self.d[self.p >> 3]
        self.p += 8
        return v

    def u16(self):
        self.align()
        v = struct.unpack_from('<H', self.d, self.p >> 3)[0]
        self.p += 16
        return v

    def rect(self):
        self.align()
        n = self.u(5)
        r = [self.s(n) for _ in range(4)]
        self.align()
        return r

    def matrix(self):
        self.align()
        if self.u(1):
            n = self.u(5)
            self.s(n), self.s(n)
        if self.u(1):
            n = self.u(5)
            self.s(n), self.s(n)
        n = self.u(5)
        self.s(n), self.s(n)
        self.align()

    def color(self, alpha):
        self.align()
        n = 4 if alpha else 3
        c = tuple(self.d[(self.p >> 3) + i] for i in range(n))
        self.p += 8 * n
        return c


class BitWriter:
    def __init__(self):
        self.bits = []

    def u(self, v, n):
        for i in range(n - 1, -1, -1):
            self.bits.append((v >> i) & 1)

    def s(self, v, n):
        self.u(v & ((1 << n) - 1), n)

    def align(self):
        while len(self.bits) % 8:
            self.bits.append(0)

    def to_bytes(self):
        self.align()
        out = bytearray()
        for i in range(0, len(self.bits), 8):
            v = 0
            for b in self.bits[i:i + 8]:
                v = (v << 1) | b
            out.append(v)
        return bytes(out)


def _signed_bits(*vals):
    """Number of bits a signed field needs to hold every value."""
    n = 1
    for v in vals:
        while not (-(1 << (n - 1)) <= v < (1 << (n - 1))):
            n += 1
    return n


# ----------------------------------------------------------------------------- file

def decompress_swf(data):
    """Return the file with its body decompressed (CWS/CFX: the header is kept as is)."""
    if data[:3] in (b'CWS', b'CFX'):
        return data[:8] + zlib.decompress(data[8:])
    return data


def compress_swf(data):
    return data[:8] + zlib.compress(data[8:], 9)


def first_tag_offset(data):
    nb = data[8] >> 3
    return 8 + (5 + 4 * nb + 7) // 8 + 4


def read_tags(data, p, end):
    """List of (code, header_start, body_start, length)."""
    out = []
    while p < end:
        h = struct.unpack_from('<H', data, p)[0]
        code, ln, hp = h >> 6, h & 63, 2
        if ln == 63:
            ln = struct.unpack_from('<I', data, p + 2)[0]
            hp = 6
        out.append((code, p, p + hp, ln))
        p += hp + ln
        if code == 0:
            break
    return out


def find_shape(data, sid):
    for t in read_tags(data, first_tag_offset(data), len(data)):
        if t[0] in (2, 22, 32, 83) and struct.unpack_from('<H', data, t[2])[0] == sid:
            return t
    raise KeyError('Shape %d not found' % sid)


def replace_tag(data, tag, new_tag):
    """Replace a top-level tag and fix the file length in the header."""
    code, h, p, ln = tag
    new_data = data[:h] + new_tag + data[p + ln:]
    delta = len(new_data) - len(data)
    old_length = struct.unpack_from('<I', data, 4)[0]
    return new_data[:4] + struct.pack('<I', old_length + delta) + new_data[8:]


# ----------------------------------------------------------------------------- shapes

def _skip_fill_style(r, ver):
    t = r.byte()
    if t == 0x00:
        r.color(ver >= 3)
    elif t in (0x10, 0x12, 0x13):
        r.matrix()
        r.align()
        cnt = r.byte() & 15
        for _ in range(cnt):
            r.byte()
            r.color(ver >= 3)
        if t == 0x13:
            r.u16()
    elif t in (0x40, 0x41, 0x42, 0x43):
        r.u16()
        r.matrix()


def _skip_fill_styles(r, ver):
    n = r.byte()
    if n == 0xFF and ver >= 2:
        n = r.u16()
    for _ in range(n):
        _skip_fill_style(r, ver)


def _skip_line_styles(r, ver):
    n = r.byte()
    if n == 0xFF:
        n = r.u16()
    for _ in range(n):
        r.u16()
        if ver == 4:
            r.align()
            fl = r.u(16)
            if ((fl >> 12) & 3) == 2:
                r.u16()
            if (fl >> 11) & 1:
                _skip_fill_style(r, ver)
            else:
                r.color(True)
        else:
            r.color(ver >= 3)


def decode_shape(data, tag):
    """Outlines of a shape: dicts with f0, f1, start (x, y) and edges ('L', dx, dy) / ('C', cx, cy, ax, ay)."""
    code, h, p, ln = tag
    ver = {2: 1, 22: 2, 32: 3, 83: 4}[code]
    r = BitReader(data, p)
    r.u16()
    r.rect()
    if ver == 4:
        r.rect()
        r.byte()
    _skip_fill_styles(r, ver)
    _skip_line_styles(r, ver)
    r.align()
    nf, nl = r.u(4), r.u(4)
    x = y = f0 = f1 = 0
    outlines = []
    cur = None
    while True:
        if r.u(1) == 0:
            fl = r.u(5)
            if fl == 0:
                break
            if fl & 1:
                n = r.u(5)
                x, y = r.s(n), r.s(n)
            if fl & 2:
                f0 = r.u(nf)
            if fl & 4:
                f1 = r.u(nf)
            if fl & 8:
                r.u(nl)
            if fl & 16:
                _skip_fill_styles(r, ver)
                _skip_line_styles(r, ver)
                r.align()
                nf, nl = r.u(4), r.u(4)
            cur = {'f0': 1 if f0 else 0, 'f1': 1 if f1 else 0, 'start': (x, y), 'edges': []}
            outlines.append(cur)
        else:
            if r.u(1):
                n = r.u(4) + 2
                if r.u(1):
                    dx, dy = r.s(n), r.s(n)
                elif r.u(1):
                    dx, dy = 0, r.s(n)
                else:
                    dx, dy = r.s(n), 0
                cur['edges'].append(('L', dx, dy))
                x += dx
                y += dy
            else:
                n = r.u(4) + 2
                cx, cy, ax, ay = r.s(n), r.s(n), r.s(n), r.s(n)
                cur['edges'].append(('C', cx, cy, ax, ay))
                x += cx + ax
                y += cy + ay
    return [o for o in outlines if o['edges']]


def outline_points(outline):
    x, y = outline['start']
    pts = [(x, y)]
    for e in outline['edges']:
        if e[0] == 'L':
            x += e[1]
            y += e[2]
        else:
            x += e[1] + e[3]
            y += e[2] + e[4]
        pts.append((x, y))
    return pts


def polygon_outline(pts, f0=1, f1=0):
    """Closed outline of straight edges through the given points (in twips, rounded to integers)."""
    pts = [(int(round(x)), int(round(y))) for x, y in pts]
    clean = []
    for q in pts:
        if not clean or clean[-1] != q:
            clean.append(q)
    if clean[0] != clean[-1]:
        clean.append(clean[0])
    edges = [('L', b[0] - a[0], b[1] - a[1]) for a, b in zip(clean, clean[1:])]
    return {'f0': f0, 'f1': f1, 'start': clean[0], 'edges': edges}


def encode_shape2(sid, outlines, color=(255, 255, 255)):
    """Body of a DefineShape2 tag (code 22) with a single solid fill and the given outlines."""
    xs, ys = [], []
    for outline in outlines:
        for (x, y) in outline_points(outline):
            xs.append(x)
            ys.append(y)
    w = BitWriter()
    w.u(sid & 0xFF, 8)
    w.u(sid >> 8, 8)
    b = (min(xs), max(xs), min(ys), max(ys))
    n = _signed_bits(*b)
    w.u(n, 5)
    for v in b:
        w.s(v, n)
    w.align()
    w.u(1, 8)
    w.u(0x00, 8)
    for v in color:
        w.u(v, 8)
    w.u(0, 8)
    w.u(1, 4)
    w.u(0, 4)
    for outline in outlines:
        x, y = outline['start']
        w.u(0, 1)
        w.u(1 | 2 | 4, 5)
        nm = _signed_bits(x, y)
        w.u(nm, 5)
        w.s(x, nm)
        w.s(y, nm)
        w.u(outline['f0'], 1)
        w.u(outline['f1'], 1)
        for e in outline['edges']:
            if e[0] == 'L':
                dx, dy = e[1], e[2]
                if dx == 0 and dy == 0:
                    continue
                w.u(1, 1)
                w.u(1, 1)
                if dx != 0 and dy != 0:
                    nn = max(_signed_bits(dx, dy), 2)
                    w.u(nn - 2, 4)
                    w.u(1, 1)
                    w.s(dx, nn)
                    w.s(dy, nn)
                elif dx == 0:
                    nn = max(_signed_bits(dy), 2)
                    w.u(nn - 2, 4)
                    w.u(0, 1)
                    w.u(1, 1)
                    w.s(dy, nn)
                else:
                    nn = max(_signed_bits(dx), 2)
                    w.u(nn - 2, 4)
                    w.u(0, 1)
                    w.u(0, 1)
                    w.s(dx, nn)
            else:
                _, cx, cy, ax, ay = e
                w.u(1, 1)
                w.u(0, 1)
                nn = max(_signed_bits(cx, cy, ax, ay), 2)
                w.u(nn - 2, 4)
                for v in (cx, cy, ax, ay):
                    w.s(v, nn)
    w.u(0, 1)
    w.u(0, 5)
    return w.to_bytes()


def long_tag(code, body):
    return struct.pack('<HI', (code << 6) | 63, len(body)) + body
