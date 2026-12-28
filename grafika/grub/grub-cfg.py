#!/usr/bin/env python3
"""Wypisuje grub.cfg nosnika: start po angielsku i po polsku, podmenu jezykow z flagami, tryb bezpiecznej grafiki."""
import os, sys, unicodedata
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'rootfs-overlay', 'usr', 'share', 'mistos'))
from jezyki import JEZYKI
def wpis(tytul, klasa, opcje, w=''):
    return f'{w}menuentry "{tytul}" --class {klasa} {{\n{w}    background_image -m stretch /boot/grub/mistos/ladowanie.png\n{w}    clear\n{w}    linux /casper/vmlinuz boot=casper fsck.mode=skip {opcje} ---\n{w}    initrd /casper/initrd\n{w}}}\n'
print('''set default=0
set timeout=12
insmod all_video
insmod png
insmod gfxmenu
# przy wlaczonym Secure Boot GRUB nie pozwala wczytac czcionek: wtedy menu uzywa samych liter bez znakow narodowych
if loadfont /boot/grub/mistos/ubuntu.pf2; then set znaki=tak; fi
loadfont /boot/grub/fonts/unicode.pf2
set gfxmode=auto
set gfxpayload=keep
terminal_output gfxterm
set theme=/boot/grub/mistos/theme.txt
export theme
''')
OBCE = {'uk': 'Ukrainian', 'be': 'Belarusian', 'ru': 'Russian', 'bg': 'Bulgarian', 'el': 'Greek', 'ja': 'Japanese', 'ko': 'Korean', 'hi': 'Hindi', 'ar': 'Arabic', 'he': 'Hebrew', 'zh_TW': 'Chinese (Traditional)', 'zh_CN': 'Chinese (Simplified)', 'sr': 'Serbian'}
def prosto(t, loc=''):
    n = unicodedata.normalize('NFKD', t.replace('ł', 'l').replace('Ł', 'L').replace('ı', 'i').replace('ø', 'o').replace('đ', 'd').replace('·', '-')).encode('ascii', 'ignore').decode(); return n if sum(c.isalpha() for c in n) * 2 > sum(c.isalpha() for c in t) else OBCE.get(loc, OBCE.get(loc[:2], loc))
def menu(f):
    print(wpis('Start or install MistOS (English)', 'mistos', 'quiet splash'))
    print(wpis('Uruchom lub zainstaluj MistOS (Polski)', 'mistos', 'quiet splash locale=pl_PL.UTF-8 keyboard-configuration/layoutcode=pl'))
    print('submenu "' + ('Language  ·  Język  ·  Sprache  ·  Langue  ·  Мова' if f('ą') == 'ą' else 'Language  -  Jezyk  -  Sprache  -  Langue') + '" --class lang {')
    for loc, _f, nazwa, _p, klaw, _m in JEZYKI:
        uklad, _, wariant = klaw.partition('+')
        print(wpis(f(nazwa, loc), loc.split('_')[1].lower(), f'quiet splash locale={loc}.UTF-8 keyboard-configuration/layoutcode={uklad}' + (f' keyboard-configuration/variantcode={wariant}' if wariant else ''), '    '), end='')
    print('}\n')
    print(wpis(f('Safe graphics mode  ·  Bezpieczna grafika'), 'safe', 'nomodeset'))
print('if [ "$znaki" = tak ]; then'); menu(lambda t, loc='': t); print('else'); menu(prosto); print('fi')
