import math
import os
import struct
import zlib

W = 1024
H = 1024
INK = (7, 11, 30)
NAVY = (13, 28, 64)
NAVY2 = (20, 44, 92)
CREAM = (246, 231, 195)
ORANGE = (238, 108, 45)
AMBER = (245, 176, 65)
TEAL = (45, 196, 182)
TEAL_D = (18, 110, 116)

px = bytearray(W * H * 3)
clip = None


def set_px(x, y, c):
    if x < 0 or y < 0 or x >= W or y >= H:
        return
    if clip is not None:
        dx = x - clip[0]
        dy = y - clip[1]
        if dx * dx + dy * dy > clip[2] * clip[2]:
            return
    i = (y * W + x) * 3
    px[i] = c[0]
    px[i + 1] = c[1]
    px[i + 2] = c[2]


def fill_rect(x0, y0, x1, y1, c):
    for y in range(int(y0), int(y1) + 1):
        for x in range(int(x0), int(x1) + 1):
            set_px(x, y, c)


def fill_circle(cx, cy, r, c):
    for y in range(int(cy - r), int(cy + r) + 1):
        for x in range(int(cx - r), int(cx + r) + 1):
            dx = x - cx
            dy = y - cy
            if dx * dx + dy * dy <= r * r:
                set_px(x, y, c)


def ring(cx, cy, r_out, r_in, c):
    for y in range(int(cy - r_out), int(cy + r_out) + 1):
        for x in range(int(cx - r_out), int(cx + r_out) + 1):
            d2 = (x - cx) * (x - cx) + (y - cy) * (y - cy)
            if r_in * r_in <= d2 <= r_out * r_out:
                set_px(x, y, c)


def rounded_rect(x0, y0, x1, y1, r, c):
    fill_rect(x0 + r, y0, x1 - r, y1, c)
    fill_rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        fill_circle(cx, cy, r, c)


def thick_line(x0, y0, x1, y1, width, c):
    steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for i in range(steps + 1):
        t = i / steps
        fill_circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, c)


def polygon(points, c):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            fill_rect(nodes[i], y, nodes[i + 1], y, c)


def sparkle(cx, cy, r, c):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
             (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
             (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
             (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], c)


def orbit_ring(cx, cy, a, b, angle, width, c):
    ca = math.cos(angle)
    sa = math.sin(angle)
    ext = a + width
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            dx = x - cx
            dy = y - cy
            u = dx * ca + dy * sa
            v = -dx * sa + dy * ca
            q = (u / a) * (u / a) + (v / b) * (v / b)
            if abs(q - 1.0) < width / b * 0.62:
                set_px(x, y, c)


GLYPHS = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    # headset arc is drawn over the head in draw() below
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    " ": ["00000"] * 7,
}


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(s, cx, y, scale, c):
    x = cx - text_width(s, scale) // 2
    for ch in s:
        glyph = GLYPHS[ch]
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    fill_rect(x + col * scale, y + row * scale,
                              x + (col + 1) * scale - 1,
                              y + (row + 1) * scale - 1, c)
        x += 6 * scale


def banner(y0, y1, body, fold):
    polygon([(150, y0 + 14), (205, y0 + 14), (205, y1 - 8),
             (150, y1 - 8), (172, (y0 + y1) // 2)], fold)
    polygon([(874, y0 + 14), (819, y0 + 14), (819, y1 - 8),
             (874, y1 - 8), (852, (y0 + y1) // 2)], fold)
    fill_rect(195, y0, 829, y1, body)
    fill_rect(195, y0, 829, y0 + 7, CREAM)
    fill_rect(195, y1 - 7, 829, y1, INK)


def draw():
    global clip
    fill_rect(0, 0, W - 1, H - 1, INK)
    for sx, sy, sr in ((70, 90, 5), (950, 120, 6), (90, 930, 6),
                       (945, 905, 5), (60, 520, 4), (965, 540, 4)):
        sparkle(sx, sy, sr * 3, TEAL_D)
    fill_circle(512, 512, 482, CREAM)
    fill_circle(512, 512, 458, ORANGE)
    for k in range(72):
        a = k * math.pi / 36
        if k % 2 == 0:
            thick_line(512 + 440 * math.cos(a), 512 + 440 * math.sin(a),
                       512 + 452 * math.cos(a), 512 + 452 * math.sin(a),
                       5, CREAM)
    fill_circle(512, 512, 430, NAVY)
    clip = (512, 512, 430)
    for k in range(24):
        if k % 2:
            continue
        a0 = k * math.pi / 12
        a1 = a0 + math.pi / 12
        polygon([(512, 535),
                 (512 + 460 * math.cos(a0), 535 + 460 * math.sin(a0)),
                 (512 + 460 * math.cos(a1), 535 + 460 * math.sin(a1))],
                NAVY2)
    fill_rect(82, 716, 942, 748, ORANGE)
    fill_rect(82, 748, 942, 762, AMBER)
    fill_rect(82, 762, 942, 782, TEAL)
    for sx, sy, sr, sc in ((250, 330, 26, CREAM), (790, 320, 20, TEAL),
                           (815, 610, 24, CREAM), (215, 620, 18, AMBER),
                           (700, 255, 14, CREAM), (330, 255, 13, TEAL)):
        sparkle(sx, sy, sr, sc)
    fill_circle(405, 520, 205, CREAM)
    fill_circle(405, 520, 205, CREAM)
    fill_circle(488, 472, 178, NAVY)
    fill_circle(330, 610, 26, AMBER)
    fill_circle(292, 470, 17, AMBER)
    orbit_ring(540, 535, 330, 118, -0.32, 15, ORANGE)
    thick_line(588, 402, 588, 318, 13, CREAM)
    fill_circle(588, 302, 27, ORANGE)
    fill_circle(588, 302, 13, AMBER)
    rounded_rect(432, 438, 462, 566, 12, TEAL)
    rounded_rect(714, 438, 744, 566, 12, TEAL)
    rounded_rect(448, 388, 728, 668, 58, CREAM)
    rounded_rect(468, 408, 708, 648, 44, INK)
    rounded_rect(498, 452, 678, 548, 40, TEAL_D)
    fill_circle(548, 500, 27, CREAM)
    fill_circle(628, 500, 27, CREAM)
    fill_circle(548, 500, 12, INK)
    fill_circle(628, 500, 12, INK)
    for gx in range(528, 660, 26):
        fill_rect(gx, 582, gx + 12, 618, TEAL)
    fill_circle(588, 638, 9, ORANGE)
    for k in range(25):
        a0 = math.pi + k * math.pi / 24
        a1 = math.pi + (k + 1) * math.pi / 24
        thick_line(588 + 158 * math.cos(a0), 540 + 158 * math.sin(a0),
                   588 + 158 * math.cos(a1), 540 + 158 * math.sin(a1),
                   17, ORANGE)
    fill_circle(430, 540, 34, ORANGE)
    fill_circle(746, 540, 34, ORANGE)
    fill_circle(430, 540, 17, AMBER)
    fill_circle(746, 540, 17, AMBER)
    thick_line(746, 566, 672, 622, 11, CREAM)
    fill_circle(664, 626, 15, ORANGE)
    polygon([(512, 668), (664, 668), (706, 716), (470, 716)], TEAL_D)
    polygon([(548, 668), (628, 668), (588, 706)], CREAM)
    fill_circle(588, 690, 10, ORANGE)
    fill_circle(824, 402, 30, AMBER)
    ring(824, 402, 30, 19, INK)
    fill_circle(824, 402, 8, INK)
    clip = None
    banner(150, 246, ORANGE, (176, 66, 30))
    draw_text("NIGHT SHIFT", 512, 172, 9, INK)
    banner(792, 888, TEAL, TEAL_D)
    draw_text("OPERATOR", 512, 814, 9, INK)
    draw_text("EST 03:00", 512, 724, 3, INK)


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw.extend(px[y * W * 3:(y + 1) * W * 3])
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
