#!/usr/bin/env python3
"""Logo i kolory systemu w jednym miejscu: znak, napis, ekran startu (Plymouth), menu GRUB, instalator.
Wymaga: rsvg-convert, python3-opencv, krój Inter.  Uzycie: python3 grafika/marka.py"""
import os, subprocess, cv2, numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); O = os.path.join(R, 'rootfs-overlay/usr/share')
FALE = '<g fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round"><path d="M16 23q8-7.4 16 0t16 0"/><path d="M16 33q8-7.4 16 0t16 0" stroke-opacity=".78"/><path d="M16 43q8-7.4 16 0t16 0" stroke-opacity=".5"/></g>'
def png(svg, cel, w, h):
    os.makedirs(os.path.dirname(cel), exist_ok=True); subprocess.run(['rsvg-convert', '-w', str(w), '-h', str(h), '-o', cel], input=svg.encode(), check=True)
def znak(w, h=None):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4a4a50"/><stop offset="1" stop-color="#17171a"/></linearGradient></defs>
<rect x="1" y="1" width="62" height="62" rx="15" fill="url(#t)"/><rect x="1.6" y="1.6" width="60.8" height="60.8" rx="14.4" fill="none" stroke="#fff" stroke-opacity=".16" stroke-width="1.2"/>{FALE}</svg>'''
def napis():   # 520 x 128, na ciemne tlo
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 128"><g transform="translate(-6 -10) scale(2.24)">{FALE}</g><text x="132" y="92" font-family="Inter Display" font-weight="600" font-size="84" letter-spacing="-2" fill="#ffffff">MistOS</text></svg>'''
png(znak(256), f'{O}/pixmaps/mistos-ikona.png', 256, 256)
png(napis(), f'{O}/pixmaps/mistos-logo.png', 260, 64)


png(znak(256), f'{R}/tylko-live/etc/calamares/branding/mistos/logo.png', 256, 256)
png(napis(), f'{R}/grafika/grub/logo.png', 380, 94)
# menu GRUB: tlo z ciemnych fal, polprzezroczysty panel, jasny wybor
t = cv2.imread(f'{O}/backgrounds/mistos/0-klasyczna-ciemna.jpg'); t = cv2.resize(t, (1920, 1080), interpolation=cv2.INTER_AREA); cv2.imwrite(f'{R}/grafika/grub/background.png', cv2.convertScaleAbs(t, alpha=.72))
def dziewiec(nazwa, r, wyp, a, obw, oa):
    """Zaokraglony prostokat pociety na 9 czesci, jak chce GRUB."""
    n = r * 2 + 4; svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}"><rect x=".5" y=".5" width="{n - 1}" height="{n - 1}" rx="{r}" fill="{wyp}" fill-opacity="{a}" stroke="{obw}" stroke-opacity="{oa}"/></svg>'
    p = '/tmp/mist9.png'; png(svg, p, n, n); i = cv2.imread(p, -1); q = r + 1
    for k, (y, x) in {'nw': (slice(0, q), slice(0, q)), 'n': (slice(0, q), slice(q, q + 2)), 'ne': (slice(0, q), slice(q + 2, n)), 'w': (slice(q, q + 2), slice(0, q)), 'c': (slice(q, q + 2), slice(q, q + 2)), 'e': (slice(q, q + 2), slice(q + 2, n)), 'sw': (slice(q + 2, n), slice(0, q)), 's': (slice(q + 2, n), slice(q, q + 2)), 'se': (slice(q + 2, n), slice(q + 2, n))}.items(): cv2.imwrite(f'{R}/grafika/grub/{nazwa}_{k}.png', i[y, x])
dziewiec('menu', 18, '#141416', .72, '#ffffff', .12); dziewiec('wybor', 10, '#f5f5f7', .96, '#ffffff', .0)
