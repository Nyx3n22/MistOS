#!/usr/bin/env python3
"""Generuje zestaw ikon MistOS (SVG). Uzycie: python3 grafika/ikony.py  (potem ./build.sh)"""
import math, os, shutil
BAZA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rootfs-overlay', 'usr', 'share', 'icons')

# kolory akcentu GNOME -> (jasny, ciemny) kolor folderu i odpowiadajacy motyw Yaru
AKCENTY = {
    'teal': ('#5fd0c9', '#23858a', 'Yaru-prussiangreen'), 'blue': ('#6db3ff', '#2a68d8', 'Yaru-blue'),
    'green': ('#7fd88f', '#2f9152', 'Yaru-olive'), 'yellow': ('#ffd766', '#d69a14', 'Yaru-yellow'),
    'orange': ('#ffad70', '#e0632a', 'Yaru'), 'red': ('#ff8d86', '#d2414b', 'Yaru-red'),
    'pink': ('#ff9fcb', '#cf4a8f', 'Yaru-magenta'), 'purple': ('#c3a1ff', '#7a4bd0', 'Yaru-purple'),
    'slate': ('#a9b9c9', '#56687c', 'Yaru-sage'),
}

def kafel(x=4, y=4, b=56, n=5.0, k=96):
    """Superelipsa: ksztalt miedzy kwadratem a kolem."""
    r, cx, cy, P = b / 2, x + b / 2, y + b / 2, []
    for i in range(k):
        t = 2 * math.pi * i / k; c, s = math.cos(t), math.sin(t)
        P.append(f'{cx + r * math.copysign(abs(c) ** (2 / n), c):.2f} {cy + r * math.copysign(abs(s) ** (2 / n), s):.2f}')
    return 'M' + 'L'.join(P) + 'Z'
K = kafel()

def ikona(jasny, ciemny, znak, kreska=3.6):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
<defs><linearGradient id="t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{jasny}"/><stop offset="1" stop-color="{ciemny}"/></linearGradient>
<linearGradient id="b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".45"/><stop offset=".35" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>
<path d="{K}" fill="#000" fill-opacity=".22" transform="translate(0 1.4)"/>
<path d="{K}" fill="url(#t)"/><path d="{K}" fill="none" stroke="url(#b)" stroke-width="1.2" transform="translate(.64 .64) scale(.98)"/>
<g fill="none" stroke="#fff" stroke-width="{kreska}" stroke-linecap="round" stroke-linejoin="round">{znak}</g>
</svg>
'''

FALA = '<path d="M16 23q8-7.4 16 0t16 0"/><path d="M16 33q8-7.4 16 0t16 0" stroke-opacity=".78"/><path d="M16 43q8-7.4 16 0t16 0" stroke-opacity=".5"/>'
Z = 'fill="#fff" stroke="none"'
def zab(n=8, r1=12.2, r2=16.4):
    P = []
    for i in range(n):
        for d, r in ((-.30, r1), (-.19, r2), (.19, r2), (.30, r1)):
            a = 2 * math.pi * (i + d) / n; P.append(f'{32 + r * math.sin(a):.2f} {32 - r * math.cos(a):.2f}')
    return 'M' + 'L'.join(P) + 'Z'

APPS = {
    'mistos-terminal': ('#4c4c53', '#131315', '<path d="M19 24l8.500 8-8.500 8" stroke-width="4.200"/><path d="M32.500 41.500h12.500" stroke-width="4.200"/>'),
    'mistos-terminal-admin': ('#c4454f', '#4c0f17', '<path d="M17.500 24l8.500 8-8.500 8" stroke-width="4.200"/><path d="M40.500 20.500l8 3v6.500c0 5.500-3.300 9.300-8 11.500-4.700-2.200-8-6-8-11.500v-6.500z" stroke-width="3"/>'),
    'mistos': ('#505056', '#161619', FALA),
    'org.gnome.Nautilus': ('#5fd0c9', '#1f7f86', f'<path {Z} fill-opacity=".7" d="M16 22.5a3.5 3.5 0 0 1 3.500-3.500h7.500l4 4h13.500a3.500 3.500 0 0 1 3.500 3.500v4H16z"/><path {Z} d="M16 28h32v14.500a3.500 3.500 0 0 1-3.500 3.500h-25a3.500 3.500 0 0 1-3.500-3.500z"/>'),
    'org.gnome.Epiphany': ('#63b7ff', '#2558d6', '<circle cx="32" cy="32" r="15"/><ellipse cx="32" cy="32" rx="6.500" ry="15" stroke-width="2.600"/><path d="M17.500 27.500h29M17.500 36.500h29" stroke-width="2.600"/>'),
    'mistos-kod': ('#5b8cff', '#2a3fb0', '<path d="M25 22 15 32l10 10M39 22l10 10-10 10" stroke-width="4"/><path d="M35.500 18.500 28.500 45.500" stroke-width="3.400"/>'),
    'mistos-foto': ('#ffb35c', '#d6456f', '<rect x="14.500" y="18" width="35" height="28" rx="6"/><circle cx="24" cy="26.500" r="3" fill="#fff" stroke="none"/><path d="M15.500 41.500l9.500-8 6.500 5.500 7.500-9.500 10 10.500"/>'),
    'mistos-skyfold': ('#86d6ff', '#4457dd', '<path d="M21.500 43.500h22a8 8 0 0 0 1.700-15.800A12.700 12.700 0 0 0 20.800 26.300a8.700 8.700 0 0 0 .7 17.200z"/><path d="M25 43 32.500 34.500 40 43" stroke-width="3"/>'),
    'mistos-konto': ('#a3a8ff', '#5b3fd6', '<circle cx="32" cy="26" r="7.200"/><path d="M18.500 46.500c1.600-7.400 6.800-10.300 13.500-10.300s11.900 2.900 13.500 10.300"/>'),
    'mistos-web': ('#5cc3ff', '#1f55d8', '<circle cx="32" cy="32" r="15.5"/><path d="M17.800 28.200q7.100-6.400 14.200 0t14.200 0" stroke-width="3"/><path d="M18.800 37.600q6.600-6 13.200 0t13.200 0" stroke-width="3"/>'),
    'mistos-nakladka': ('#4d4d55', '#17171b', '<rect x="14" y="15.500" width="36" height="7" rx="3.500" fill="#fff" stroke="none"/><path d="M23.500 29h17c5 0 7.200 3.900 8.300 9.200.900 4.500.200 8.300-2.700 8.300-2.500 0-3.700-3.300-5.900-5.500H23.800c-2.200 2.200-3.400 5.500-5.900 5.500-2.900 0-3.600-3.800-2.700-8.300C16.300 32.900 18.500 29 23.500 29z" stroke-width="2.900"/><path d="M24.500 32.800v5M22 35.300h5" stroke-width="2.500"/><path d="M39.500 35.300h.01" stroke-width="4"/>'),
    'mistos-przegladarki': ('#7ea6ff', '#4b3fd0', '<rect x="15" y="18" width="34" height="28" rx="5"/><path d="M15 27h34" stroke-width="2.800"/><path d="M21 22.600h.01M26 22.600h.01" stroke-width="3"/><path d="M32 31v9M27.800 36.300 32 40.500l4.200-4.200" stroke-width="3"/>'),
    'org.gnome.Settings': ('#9fb0c2', '#46576b', f'<path {Z} fill-rule="evenodd" d="{zab()}M32 26.200a5.800 5.800 0 1 0 0 11.600a5.800 5.800 0 1 0 0-11.600z"/>'),
    'mistos-personalizacja': ('#ff9fbf', '#8d4be0', f'<path d="M32 16c-9.400 0-16.500 6.900-16.500 15.700C15.500 40.800 22.400 48 31 48c3 0 4.200-2.200 3.200-4.600-1.200-2.900.6-5.400 3.900-5.400h4.600c3.500 0 5.800-2.500 5.800-6.300C48.500 22.900 41.400 16 32 16z"/><g {Z}><circle cx="23.500" cy="31" r="2.700"/><circle cx="28.500" cy="23.800" r="2.700"/><circle cx="37" cy="24" r="2.700"/><circle cx="41.500" cy="31" r="2.700"/></g>'),
    'org.gnome.Software': ('#66c7f4', '#1c6fb8', '<path d="M18.500 25h27l1.800 18.500a3.400 3.400 0 0 1-3.400 3.700H20.100a3.400 3.400 0 0 1-3.400-3.700z"/><path d="M25.500 29v-5.500a6.500 6.500 0 0 1 13 0V29"/>'),
    'mistos-sklep': ('#58d6c9', '#2f62d9', '<path d="M18.500 25h27l1.800 18.500a3.400 3.400 0 0 1-3.400 3.700H20.100a3.400 3.400 0 0 1-3.400-3.700z"/><path d="M25.500 25v-1.500a6.500 6.500 0 0 1 13 0V25"/><path d="M23.500 34q4.200-3.900 8.500 0t8.500 0M23.500 40.500q4.200-3.900 8.500 0t8.500 0" stroke-width="2.900"/>'),
    'mistos-bluetooth': ('#6fb2ff', '#2257d8', '<path d="M24 24.500l16 15-8 8v-31l8 8-16 15"/>'),
    'mistos-ekran': ('#a78bff', '#5a3bd0', '<rect x="14.500" y="18" width="35" height="23" rx="4"/><path d="M26 48.500h12M32 41v7.500"/>'),
    'mistos-dzwiek': ('#7fe0a0', '#1f8a5b', '<path d="M17 27.500h6l8.500-7.500v24l-8.500-7.500h-6z" fill="#fff"/><path d="M38 27a7.500 7.500 0 0 1 0 10M43 22a14.500 14.500 0 0 1 0 20"/>'),
    'mistos-zasilanie': ('#b6e36a', '#4c962b', '<path d="M35 14.500L20.500 34.500H31l-2.500 15L43.500 29H33z" fill="#fff" stroke-width="2"/>'),
    'mistos-powiadomienia': ('#ffb866', '#e2662c', '<path d="M20 40.500c3-3 3.500-5.500 3.500-11a8.500 8.500 0 0 1 17 0c0 5.500.5 8 3.500 11z"/><path d="M28.500 46a3.800 3.800 0 0 0 7 0"/>'),
    'mistos-mysz': ('#c3a1ff', '#7a4bd0', '<rect x="22" y="14.500" width="20" height="35" rx="10"/><path d="M32 21.500v6"/>'),
    'mistos-klawiatura': ('#6fdcc0', '#187a78', '<rect x="12.500" y="21" width="39" height="23" rx="5"/><path d="M20 28.500h.01M26 28.500h.01M32 28.500h.01M38 28.500h.01M44 28.500h.01" stroke-width="3.800"/><path d="M24 37h16"/>'),
    'mistos-ulatwienia': ('#7ea6ff', '#3348cf', '<circle cx="32" cy="18.500" r="3" fill="#fff"/><path d="M18.500 26.500c9 2.500 18 2.500 27 0M32 28.500v8.500l-6 11.500M32 37l6 11.500"/>'),
    'mistos-drukarki': ('#9fb0c2', '#46576b', '<path d="M22 26V15.500h20V26"/><path d="M22 42h-5v-13.500a3 3 0 0 1 3-3h24a3 3 0 0 1 3 3V42h-5"/><rect x="22" y="36" width="20" height="13" rx="2"/>'),
    'mistos-instalator': ('#ffcf6b', '#e2703a', '<path d="M32 15v17M25 25.500 32 32.500l7-7"/><path d="M20.500 32.500 16.500 40v5.500a3 3 0 0 0 3 3h25a3 3 0 0 0 3-3V40l-4-7.500"/><path d="M16.500 40h31"/><path d="M41.500 44.300h.01" stroke-width="3.800"/>'),
    'mistos-zadania': ('#7fe0a0', '#1f8a5b', '<path d="M14.500 33.500h7.200l4.300-12 7.200 22.500 5-15.500 2.600 5h8.700"/>'),
    'org.gnome.SystemMonitor': ('#7fe0a0', '#1f8a5b', '<path d="M14.500 33.500h7.200l4.300-12 7.200 22.500 5-15.500 2.600 5h8.700"/>'),
    'org.gnome.Terminal': ('#3b4a5a', '#111a23', '<path d="M19 23.500l8.500 8.500-8.500 8.500" stroke="#7fe6de"/><path d="M32.500 41.500h12.500"/>'),
    'org.gnome.TextEditor': ('#ffd27a', '#ef8f2f', '<path d="M18 21h28M18 29.500h28M18 38h12"/><path d="M36 44.500l1.200-4.700 8-8a2.400 2.400 0 0 1 3.500 3.500l-8 8z" stroke-width="2.800"/>'),
    'org.gnome.Papers': ('#ff8f86', '#cc3b4d', '<path d="M22 15.500h13.500l8.500 8.500v21a3.500 3.500 0 0 1-3.500 3.500h-18.500a3.500 3.500 0 0 1-3.500-3.500V19a3.500 3.500 0 0 1 3.500-3.500z"/><path d="M35 16v8.500h8.500" stroke-width="3"/><path d="M26 33h12M26 39.500h8" stroke-width="3"/>'),
    'org.gnome.Yelp': ('#8fb4ff', '#3d5fd0', '<path d="M25 26.200a7.200 7.200 0 1 1 10.600 6.300c-2.400 1.300-3.600 2.700-3.600 5.300"/><path d="M32 45.200h.01" stroke-width="4.800"/>'),
    'steam': ('#5877a8', '#1a2540', '<path d="M22.500 22.500h19c5 0 8 5 9 12.500.7 5.400-1 8.500-4 8.500-2.600 0-4-2-6-5h-17c-2 3-3.400 5-6 5-3 0-4.700-3.100-4-8.500 1-7.500 4-12.500 9-12.500z"/><path d="M24.500 27v6M21.500 30h6" stroke-width="3"/><path d="M38 31.800h.01M42.300 28.200h.01" stroke-width="4"/>'),
    'timeshift': ('#6fdcc0', '#187a78', '<path d="M18.300 26.200A15 15 0 1 1 17 32.500"/><path d="M17.500 18.800v7.900h7.900"/><path d="M32 24v8.500l5.500 3.500"/>'),
    'mistos-sterowniki': ('#a8e06a', '#3f8f2c', '<rect x="20" y="20" width="24" height="24" rx="4"/><rect x="27.500" y="27.500" width="9" height="9" rx="1.500" stroke-width="2.800"/><path d="M26.500 14.800v5M32 14.800v5M37.500 14.800v5M26.500 44.200v5M32 44.200v5M37.500 44.200v5M14.800 26.500h5M14.800 32h5M14.800 37.500h5M44.200 26.500h5M44.200 32h5M44.200 37.500h5" stroke-width="2.800"/>'),
    'mistos-ochrona': ('#6fe0a2', '#14805c', '<path d="M32 14.500l14 5v11c0 8.800-5.800 15.200-14 19-8.200-3.800-14-10.200-14-19v-11z"/><path d="M25.500 32l4.800 4.800 8.500-9"/>'),
    'mistos-aktualizacje': ('#ffb866', '#e2562c', '<path d="M46.500 29.500A15 15 0 0 0 20 22.500M17.500 34.500A15 15 0 0 0 44 41.500"/><path d="M19.500 15.500v7.500H27M44.500 48.500V41H37"/><path d="M32 25.500v11M27.800 32.500 32 36.700l4.200-4.200" stroke-width="3"/>'),
    'mistos-ai': ('#a78bff', '#4a35c9', '<path d="M30 16.500c1.300 8 5.500 12.200 13.500 13.500C35.500 31.300 31.300 35.500 30 43.500 28.700 35.500 24.500 31.300 16.500 30 24.500 28.700 28.700 24.500 30 16.500z" fill="#fff" stroke-width="2"/><path d="M43.500 38c.6 3.700 2.300 5.400 6 6-3.700.6-5.400 2.300-6 6-.6-3.700-2.300-5.400-6-6 3.700-.6 5.400-2.300 6-6z" fill="#fff" fill-opacity=".8" stroke="none"/>'),
    'mistos-wlasciwosci': ('#8fb4d9', '#3d5f8f', '<path d="M21 15.500h14.500l9 9v20.500a3.500 3.500 0 0 1-3.500 3.500H21a3.500 3.500 0 0 1-3.500-3.500V19a3.500 3.500 0 0 1 3.500-3.500z"/><path d="M31 32v8.500"/><path d="M31 25.800h.01" stroke-width="4.400"/>'),
    'mistos-wine': ('#d58bf0', '#7a2d9c', '<path d="M23.500 16h17c1.200 9-1.500 16.500-8.500 16.500S22.300 25 23.500 16z"/><path d="M32 33v13M25 47.500h14"/><path d="M23.500 23.500h17" stroke-width="2.800"/>'),
    'preferences-system-network': ('#7fb8e8', '#2f6aa6', '<path d="M16.500 27a22 22 0 0 1 31 0M22 33.500a14 14 0 0 1 20 0"/><path d="M32 42h.01" stroke-width="6.500"/>'),
    'preferences-desktop-locale': ('#8ed0c4', '#2d7f8d', '<path d="M20 48V17M20 18.500c8-4 14 4 24 0v17c-10 4-16-4-24 0"/>'),
}
ALIASY = {'mistos-web': ['web-browser'], 'org.gnome.Nautilus': ['system-file-manager', 'nautilus'], 'org.gnome.Settings': ['preferences-system', 'gnome-control-center', 'org.gnome.Settings.Devel'],
          'org.gnome.Terminal': ['utilities-terminal', 'gnome-terminal'], 'org.gnome.Software': ['system-software-install'],
          'org.gnome.SystemMonitor': ['utilities-system-monitor'], 'org.gnome.TextEditor': ['accessories-text-editor'], 'org.gnome.Yelp': ['help-browser', 'system-help'],
          'mistos-wine': ['wine'], 'mistos-sterowniki': ['jockey']}

ZNAKI = {   # znak na folderze
    'folder': '', 'folder-documents': '<path d="M26 34h12M26 39.500h8"/>', 'folder-download': '<path d="M32 31v10.500M27.300 37 32 41.700l4.700-4.700"/>',
    'folder-music': '<path d="M28.500 41V31.500l8.500-1.800V39"/><circle cx="26.700" cy="41" r="1.800"/><circle cx="35.200" cy="39" r="1.800"/>',
    'folder-pictures': '<path d="M24.500 42.500l5-6.500 3.500 4 2.500-2.800 4 5.300z"/><path d="M36.800 32.500h.01" stroke-width="4"/>',
    'folder-videos': '<path d="M28.500 31v11l9-5.500z"/>', 'folder-templates': '<rect x="26" y="31" width="12" height="11.500" rx="2"/><path d="M26 35.500h12"/>',
    'folder-publicshare': '<circle cx="32" cy="33.500" r="2.900"/><path d="M26 42.500c.8-3.600 3-5 6-5s5.200 1.400 6 5"/>', 'user-home': '<path d="M25.500 37l6.500-6 6.500 6M27.700 35.800v6.700h8.600v-6.700"/>',
    'user-desktop': '<rect x="25" y="31" width="14" height="9" rx="1.800"/><path d="M29.500 43h5"/>', 'folder-skyfold': '<path d="M28 42h8.500a3.300 3.300 0 0 0 .6-6.500 5.200 5.200 0 0 0-10-.4A3.500 3.500 0 0 0 28 42z"/>', 'folder-remote': '<circle cx="32" cy="37" r="5.500"/><path d="M26.500 37h11"/>',
}
def folder(j, c, znak):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
<defs><linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{j}"/><stop offset="1" stop-color="{c}"/></linearGradient></defs>
<path d="M6 44.500V16.500A6.500 6.500 0 0 1 12.500 10h11.600c1.700 0 3.300.7 4.500 1.900l2.900 2.900c.8.800 1.800 1.200 2.900 1.200h17.100a6.500 6.500 0 0 1 6.500 6.500v22H6z" fill="{c}"/>
<path d="M11 20h42v12H11z" fill="#fff" fill-opacity=".85"/>
<path d="M6 29.500a5.500 5.500 0 0 1 5.500-5.500h41a5.500 5.500 0 0 1 5.500 5.500v18a7.500 7.500 0 0 1-7.500 7.500h-37a7.500 7.500 0 0 1-7.500-7.500z" fill="url(#f)"/>
<path d="M7 29.500a4.500 4.500 0 0 1 4.500-4.500h41a4.500 4.500 0 0 1 4.500 4.500" fill="none" stroke="#fff" stroke-opacity=".45" stroke-width="1.200"/>
<g fill="none" stroke="#fff" stroke-opacity=".92" stroke-width="2.800" stroke-linecap="round" stroke-linejoin="round" transform="translate(0 2.500)">{znak}</g>
</svg>
'''
def kosz(pelny):
    papier = '<path d="M21 20l5-9 8 3 6-4 4 10z" fill="#fff" fill-opacity=".9"/>' if pelny else ''
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
<defs><linearGradient id="k" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e3eef0"/><stop offset="1" stop-color="#8ba6ad"/></linearGradient></defs>{papier}
<path d="M14 20h36l-3.600 33.300A5.200 5.200 0 0 1 41.200 58H22.800a5.200 5.200 0 0 1-5.200-4.700z" fill="url(#k)"/><rect x="10" y="15" width="44" height="7" rx="3.500" fill="#f4fafb"/>
<g fill="none" stroke="#3f6a73" stroke-opacity=".55" stroke-width="2.800" stroke-linecap="round"><path d="M21 34q5.500-5 11 0t11 0M22 41.500q5-4.600 10 0t10 0M23 49q4.500-4.200 9 0t9 0"/></g></svg>
'''

def zapisz(motyw, kat, nazwa, svg):
    d = os.path.join(BAZA, motyw, 'scalable', kat); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, nazwa + '.svg'), 'w').write(svg)
KAT = {'apps': 'Applications', 'ui': 'Actions', 'mimetypes': 'MimeTypes'}
def indeks(motyw, dziedziczy, katalogi):
    t = f'[Icon Theme]\nName={motyw}\nComment=Ikony MistOS\nInherits={dziedziczy}\nExample=folder\nDirectories={",".join("scalable/" + k for k in katalogi)}\n'
    for k in katalogi:
        t += f'\n[scalable/{k}]\nContext={KAT.get(k, "Places")}\nSize=64\nMinSize=8\nMaxSize=512\nType=Scalable\n'
    open(os.path.join(BAZA, motyw, 'index.theme'), 'w').write(t)

if __name__ == '__main__':
    if os.path.isdir(BAZA):
        for m in os.listdir(BAZA):
            if not m.startswith('MistOS'): continue
            for r, _d, f in os.walk(os.path.join(BAZA, m)):
                if os.path.basename(r) != 'mimetypes': [os.remove(os.path.join(r, x)) for x in f]   # ikony plikow robi pliki.py
    for n, a in APPS.items():
        for x in [n] + ALIASY.get(n, []): zapisz('MistOS', 'apps', x, ikona(*a))
    # ikony wlasnych aplikacji takze w motywie zapasowym, zeby dzialaly z dowolnym zestawem ikon
    for n in [x for x in APPS if x.startswith('mistos')]: zapisz('hicolor', 'apps', n, ikona(*APPS[n]))
    # przyciski okien: cienkie, rowne linie zamiast drobnych znaczkow Yaru
    for n, d in {'window-close-symbolic': 'M4.250 3.300 8 7.050l3.750-3.750.950.950L8.950 8l3.750 3.750-.950.950L8 8.950 4.250 12.700l-.950-.950L7.050 8 3.300 4.250z', 'window-minimize-symbolic': 'M3 7.400h10v1.250H3z',
                 'window-maximize-symbolic': 'M5 3h6a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm0 1.250a.750.750 0 0 0-.750.750v6c0 .410.340.750.750.750h6a.750.750 0 0 0 .750-.750V5a.750.750 0 0 0-.750-.750z',
                 'window-restore-symbolic': 'M4.750 5.500h4a1.750 1.750 0 0 1 1.750 1.750v4A1.750 1.750 0 0 1 8.750 13h-4A1.750 1.750 0 0 1 3 11.250v-4A1.750 1.750 0 0 1 4.750 5.500zm0 1.250a.500.500 0 0 0-.500.500v4c0 .280.220.500.500.500h4a.500.500 0 0 0 .500-.500v-4a.500.500 0 0 0-.500-.500zM6 3h5a2 2 0 0 1 2 2v5a1 1 0 0 1-1 1h-.250V5a.750.750 0 0 0-.750-.750H5V4a1 1 0 0 1 1-1z'}.items():
        zapisz('MistOS', 'ui', n, f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="{d}"/></svg>')
    zapisz('MistOS', 'ui', 'adw-expander-arrow-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16"><path d="M3.500 10a.5.5 0 0 1-.330-.875l4.500-4a.5.5 0 0 1 .664 0l4.500 4a.5.5 0 0 1-.664.748L8 6.170 3.832 9.873A.5.5 0 0 1 3.500 10z" fill="#808080"/></svg>')
    zapisz('MistOS', 'ui', 'application-x-executable-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M4 2h8a2.500 2.500 0 0 1 2.500 2.500v7A2.500 2.500 0 0 1 12 14H4a2.500 2.500 0 0 1-2.500-2.500v-7A2.500 2.500 0 0 1 4 2zm0 1.500a1 1 0 0 0-1 1V6h10V4.500a1 1 0 0 0-1-1zM3 7.500v4a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1v-4z"/></svg>')
    zapisz('hicolor', 'apps', 'trophy-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M4 1h8v1.500h2.500V5A3.200 3.200 0 0 1 11.500 8.200 4 4 0 0 1 8.900 9.900V12H11a1 1 0 0 1 1 1v2H4v-2a1 1 0 0 1 1-1h2.100V9.900A4 4 0 0 1 4.500 8.200 3.200 3.200 0 0 1 1.500 5V2.500H4zM3 4v1c0 .700.350 1.250.950 1.500A8 8 0 0 1 4 4zm10 0h-1a8 8 0 0 1 .050 2.500C12.650 6.250 13 5.700 13 5z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-lubie-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M8.700 1.300a1.700 1.700 0 0 0-1.560 1.020L5.200 6.750H3A1.750 1.750 0 0 0 1.250 8.500v4.250A1.750 1.750 0 0 0 3 14.500h8.350a2.250 2.250 0 0 0 2.210-1.830l.850-4.500A2.250 2.250 0 0 0 12.200 5.500h-1.900l.300-2.200A1.750 1.750 0 0 0 8.870 1.300zM6.250 7.660 8.510 2.920a.200.200 0 0 1 .180-.120.250.250 0 0 1 .250.280L8.570 6.150a.750.750 0 0 0 .740.850h2.890a.750.750 0 0 1 .740.890l-.860 4.500a.750.750 0 0 1-.730.610h-5.100zM3 8.250h1.750V13H3a.250.250 0 0 1-.250-.250V8.500A.250.250 0 0 1 3 8.250z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-nielubie-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M8.700 1.300a1.700 1.700 0 0 0-1.560 1.020L5.200 6.750H3A1.750 1.750 0 0 0 1.250 8.500v4.250A1.750 1.750 0 0 0 3 14.500h8.350a2.250 2.250 0 0 0 2.210-1.830l.850-4.500A2.250 2.250 0 0 0 12.200 5.500h-1.900l.300-2.200A1.750 1.750 0 0 0 8.870 1.300zM6.250 7.660 8.510 2.920a.200.200 0 0 1 .180-.120.250.250 0 0 1 .250.280L8.570 6.150a.750.750 0 0 0 .740.850h2.890a.750.750 0 0 1 .740.890l-.860 4.500a.750.750 0 0 1-.730.610h-5.100zM3 8.250h1.750V13H3a.250.250 0 0 1-.250-.250V8.500A.250.250 0 0 1 3 8.250z" transform="rotate(180 8 8)"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-dluzej-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M2 3h12v1.500H2zM2 6h12v1.500H2zM2 9h12v1.500H2zM2 12h8v1.500H2z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-krocej-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M2 5h12v1.500H2zM2 9h7v1.500H2z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-megafon-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M13.400 2.200 2 5.900a.750.750 0 0 0-.500.700v2.800a.750.750 0 0 0 .500.700l1.750.570V12a2.500 2.500 0 0 0 4.950.520l4.700 1.530a.750.750 0 0 0 1-.750V2.900a.750.750 0 0 0-1-.700zM12.900 3.950v8.300L3 9V7.150zM5.250 11.150l2 .650a1 1 0 0 1-2-.050z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-strzalka-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M12.15 9.50L12.18 9.72L12.26 9.93L12.40 10.10L12.57 10.24L12.78 10.32L13.00 10.35L13.22 10.32L13.43 10.24L13.60 10.10L13.74 9.93L13.82 9.72L13.85 9.50L13.85 3.00L13.82 2.78L13.74 2.58L13.60 2.40L13.43 2.26L13.22 2.18L13.00 2.15L6.50 2.15L6.28 2.18L6.07 2.26L5.90 2.40L5.76 2.57L5.68 2.78L5.65 3.00L5.68 3.22L5.76 3.42L5.90 3.60L6.08 3.74L6.28 3.82L6.50 3.85L10.95 3.85L2.40 12.40L2.26 12.58L2.18 12.78L2.15 13.00L2.18 13.22L2.26 13.43L2.40 13.60L2.57 13.74L2.78 13.82L3.00 13.85L3.22 13.82L3.42 13.74L3.60 13.60L12.15 5.05z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-zakreslacz-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M4.61 10.93L4.62 11.13L4.70 11.26L4.82 11.36L5.01 11.40L8.25 11.00L8.43 10.93L13.89 5.07L13.97 4.94L14.00 4.82L13.98 4.67L13.92 4.57L11.04 1.88L10.94 1.82L10.78 1.80L10.56 1.88L5.16 7.79L5.11 7.93zM13.71 14.77L13.90 14.69L14.07 14.57L14.19 14.40L14.27 14.21L14.30 14.00L14.27 13.79L14.19 13.60L14.07 13.43L13.90 13.31L13.71 13.23L13.50 13.20L2.50 13.20L2.29 13.23L2.10 13.31L1.93 13.43L1.81 13.60L1.73 13.79L1.70 14.00L1.73 14.21L1.81 14.40L1.93 14.57L2.10 14.69L2.29 14.77L2.50 14.80L13.50 14.80z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-skyfold-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M11.00 4.20L10.38 3.69L9.67 3.31L8.90 3.08L8.10 3.00L7.30 3.08L6.53 3.31L5.82 3.69L5.20 4.20L4.69 4.82L4.31 5.53L4.08 6.30L4.04 6.68L3.51 6.84L2.98 7.12L2.51 7.51L2.12 7.98L1.84 8.51L1.66 9.10L1.60 9.70L1.66 10.30L1.84 10.89L2.12 11.42L2.51 11.89L2.98 12.28L3.51 12.56L4.10 12.74L4.70 12.80L11.70 12.80L12.32 12.74L12.92 12.56L13.48 12.26L13.96 11.86L14.36 11.38L14.66 10.82L14.84 10.22L14.90 9.60L14.84 8.98L14.66 8.38L14.36 7.82L13.96 7.34L13.48 6.94L12.92 6.64L12.32 6.46L12.14 6.44L12.12 6.30L11.89 5.53L11.51 4.82zM10.54 6.09L10.75 6.86L10.86 7.13L11.01 7.36L11.22 7.56L11.58 7.78L12.37 7.99L12.67 8.15L12.93 8.37L13.15 8.63L13.31 8.93L13.41 9.26L13.44 9.60L13.41 9.94L13.31 10.27L13.15 10.57L12.93 10.83L12.67 11.05L12.37 11.21L12.04 11.31L11.63 11.35L10.99 11.35L8.73 8.74L8.49 8.56L8.20 8.50L7.91 8.56L7.67 8.74L5.41 11.35L4.77 11.35L4.38 11.31L4.07 11.22L3.79 11.07L3.54 10.86L3.33 10.61L3.18 10.33L3.09 10.02L3.06 9.70L3.09 9.38L3.18 9.07L3.33 8.79L3.54 8.54L3.79 8.33L4.07 8.18L4.73 7.95L5.07 7.70L5.25 7.48L5.38 7.23L5.46 6.96L5.51 6.58L5.66 6.09L5.90 5.63L6.23 5.23L6.63 4.90L7.09 4.66L7.58 4.51L8.10 4.46L8.62 4.51L9.11 4.66L9.57 4.90L9.97 5.23L10.30 5.63zM7.26 11.35L8.20 10.27L9.14 11.35z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-skyfold-praca-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M7.57 10.13L7.81 10.29L8.10 10.35L8.39 10.29L8.63 10.13L8.79 9.89L8.85 9.60L8.85 7.31L9.37 7.83L9.61 7.99L9.90 8.05L10.19 7.99L10.43 7.83L10.59 7.59L10.65 7.30L10.59 7.01L10.43 6.77L8.63 4.97L8.39 4.81L8.10 4.75L7.81 4.81L7.57 4.97L5.77 6.77L5.61 7.01L5.55 7.30L5.61 7.59L5.77 7.83L6.01 7.99L6.30 8.05L6.59 7.99L6.83 7.83L7.35 7.31L7.35 9.60L7.41 9.89zM11.00 4.20L10.38 3.69L9.67 3.31L8.90 3.08L8.10 3.00L7.30 3.08L6.53 3.31L5.82 3.69L5.20 4.20L4.69 4.82L4.31 5.53L4.08 6.30L4.04 6.68L3.51 6.84L2.98 7.12L2.51 7.51L2.12 7.98L1.84 8.51L1.66 9.10L1.60 9.70L1.66 10.30L1.84 10.89L2.12 11.42L2.51 11.89L2.98 12.28L3.51 12.56L4.10 12.74L4.70 12.80L11.70 12.80L12.32 12.74L12.92 12.56L13.48 12.26L13.96 11.86L14.36 11.38L14.66 10.82L14.84 10.22L14.90 9.60L14.84 8.98L14.66 8.38L14.36 7.82L13.96 7.34L13.48 6.94L12.92 6.64L12.32 6.46L12.14 6.44L12.12 6.30L11.89 5.53L11.51 4.82zM10.75 6.86L10.86 7.13L11.01 7.36L11.22 7.56L11.58 7.78L12.37 7.99L12.67 8.15L12.93 8.37L13.15 8.63L13.31 8.93L13.41 9.26L13.44 9.60L13.41 9.94L13.31 10.27L13.15 10.57L12.93 10.83L12.67 11.05L12.37 11.21L12.04 11.31L11.63 11.35L4.77 11.35L4.38 11.31L4.07 11.22L3.79 11.07L3.54 10.86L3.33 10.61L3.18 10.33L3.09 10.02L3.06 9.70L3.09 9.38L3.18 9.07L3.33 8.79L3.54 8.54L3.79 8.33L4.07 8.18L4.73 7.95L5.07 7.70L5.25 7.48L5.38 7.23L5.46 6.96L5.51 6.58L5.66 6.09L5.90 5.63L6.23 5.23L6.63 4.90L7.09 4.66L7.58 4.51L8.10 4.46L8.62 4.51L9.11 4.66L9.57 4.90L9.97 5.23L10.30 5.63L10.54 6.09z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-skyfold-blad-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M7.36 8.61L7.53 8.87L7.79 9.04L8.10 9.10L8.41 9.04L8.67 8.87L8.84 8.61L8.90 8.30L8.90 5.60L8.84 5.29L8.67 5.03L8.41 4.86L8.10 4.80L7.79 4.86L7.53 5.03L7.36 5.29L7.30 5.60L7.30 8.30zM10.38 3.69L9.67 3.31L8.90 3.08L8.10 3.00L7.30 3.08L6.53 3.31L5.82 3.69L5.20 4.20L4.69 4.82L4.31 5.53L4.08 6.30L4.04 6.68L3.51 6.84L2.98 7.12L2.51 7.51L2.12 7.98L1.84 8.51L1.66 9.10L1.60 9.70L1.66 10.30L1.84 10.89L2.12 11.42L2.51 11.89L2.98 12.28L3.51 12.56L4.10 12.74L4.70 12.80L11.70 12.80L12.32 12.74L12.92 12.56L13.48 12.26L13.96 11.86L14.36 11.38L14.66 10.82L14.84 10.22L14.90 9.60L14.84 8.98L14.66 8.38L14.36 7.82L13.96 7.34L13.48 6.94L12.92 6.64L12.32 6.46L12.14 6.44L12.12 6.30L11.89 5.53L11.51 4.82L11.00 4.20zM10.86 7.13L11.01 7.36L11.22 7.56L11.58 7.78L12.37 7.99L12.67 8.15L12.93 8.37L13.15 8.63L13.31 8.93L13.41 9.26L13.44 9.60L13.41 9.94L13.31 10.27L13.15 10.57L12.93 10.83L12.67 11.05L12.37 11.21L12.04 11.31L11.63 11.35L8.50 11.35L8.66 11.27L8.87 11.06L9.00 10.79L9.05 10.50L9.00 10.21L8.87 9.94L8.66 9.73L8.39 9.60L8.10 9.55L7.81 9.60L7.54 9.73L7.33 9.94L7.20 10.21L7.15 10.50L7.20 10.79L7.33 11.06L7.54 11.27L7.70 11.35L4.77 11.35L4.38 11.31L4.07 11.22L3.79 11.07L3.54 10.86L3.33 10.61L3.18 10.33L3.09 10.02L3.06 9.70L3.09 9.38L3.18 9.07L3.33 8.79L3.54 8.54L3.79 8.33L4.07 8.18L4.73 7.95L5.07 7.70L5.25 7.48L5.38 7.23L5.46 6.96L5.51 6.58L5.66 6.09L5.90 5.63L6.23 5.23L6.63 4.90L7.09 4.66L7.58 4.51L8.10 4.46L8.62 4.51L9.11 4.66L9.57 4.90L9.97 5.23L10.30 5.63L10.54 6.09L10.75 6.86z"/></svg>')
    zapisz('hicolor', 'apps', 'text-x-script-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" fill-rule="evenodd" d="M0.76 7.58L0.68 7.78L0.65 8.00L0.68 8.22L0.76 8.43L0.90 8.60L4.40 12.10L4.58 12.24L4.78 12.32L5.00 12.35L5.22 12.32L5.42 12.24L5.60 12.10L5.74 11.93L5.82 11.72L5.85 11.50L5.82 11.28L5.74 11.07L5.60 10.90L2.70 8.00L5.60 5.10L5.74 4.92L5.82 4.72L5.85 4.50L5.82 4.28L5.74 4.08L5.60 3.90L5.42 3.76L5.22 3.68L5.00 3.65L4.78 3.68L4.58 3.76L4.40 3.90L0.90 7.40zM5.99 13.45L6.08 13.65L6.22 13.82L6.40 13.95L6.61 14.03L6.83 14.05L7.05 14.01L7.25 13.92L7.42 13.78L7.55 13.60L7.63 13.39L10.03 2.99L10.05 2.77L10.01 2.55L9.92 2.35L9.78 2.18L9.60 2.05L9.39 1.97L9.17 1.95L8.95 1.99L8.75 2.08L8.58 2.22L8.45 2.40L8.37 2.61L5.97 13.01L5.95 13.23zM10.26 11.08L10.18 11.28L10.15 11.50L10.18 11.72L10.26 11.93L10.40 12.10L10.57 12.24L10.78 12.32L11.00 12.35L11.22 12.32L11.43 12.24L11.60 12.10L15.10 8.60L15.24 8.43L15.32 8.22L15.35 8.00L15.32 7.78L15.24 7.58L15.10 7.40L11.60 3.90L11.43 3.76L11.22 3.68L11.00 3.65L10.78 3.68L10.57 3.76L10.40 3.90L10.26 4.07L10.18 4.28L10.15 4.50L10.18 4.72L10.26 4.92L10.40 5.10L13.30 8.00L10.40 10.90z"/></svg>')
    zapisz('hicolor', 'apps', 'mistos-ai-symbolic', '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path fill="#2e3436" d="M7 1c.6 4 2.400 5.800 6 6-3.600.4-5.400 2.200-6 6-.6-3.800-2.400-5.600-6-6 3.600-.2 5.400-2 6-6zM13 10c.3 1.900 1 2.700 3 3-2 .3-2.700 1.100-3 3-.3-1.900-1-2.700-3-3 2-.3 2.700-1.100 3-3z"/></svg>\n')
    zapisz('MistOS', 'places', 'user-trash', kosz(False)); zapisz('MistOS', 'places', 'user-trash-full', kosz(True))
    indeks('MistOS', 'Yaru,Adwaita,hicolor', ['apps', 'places', 'ui', 'mimetypes'])
    for ak, (j, c, yaru) in AKCENTY.items():
        for n, z in ZNAKI.items(): zapisz(f'MistOS-{ak}', 'places', n, folder(j, c, z))
        indeks(f'MistOS-{ak}', f'MistOS,{yaru},Yaru,Adwaita,hicolor', ['places'])
    print('ikony gotowe')
