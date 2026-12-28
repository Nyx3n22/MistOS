#!/usr/bin/env python3
"""Wypisuje grub.cfg nosnika: start po angielsku i po polsku, podmenu jezykow z flagami, tryb bezpiecznej grafiki."""
import os, sys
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
loadfont /boot/grub/mistos/ubuntu.pf2
loadfont /boot/grub/fonts/unicode.pf2
set gfxmode=auto
set gfxpayload=keep
terminal_output gfxterm
set theme=/boot/grub/mistos/theme.txt
export theme
''')
print(wpis('Start or install MistOS (English)', 'mistos', 'quiet splash'))
print(wpis('Uruchom lub zainstaluj MistOS (Polski)', 'mistos', 'quiet splash locale=pl_PL.UTF-8 keyboard-configuration/layoutcode=pl'))
print('submenu "Language  ·  Język  ·  Sprache  ·  Langue  ·  Мова" --class lang {')
for loc, _f, nazwa, _p, klaw, _m in JEZYKI:
    uklad, _, wariant = klaw.partition('+')
    print(wpis(nazwa, loc.split('_')[1].lower(), f'quiet splash locale={loc}.UTF-8 keyboard-configuration/layoutcode={uklad}' + (f' keyboard-configuration/variantcode={wariant}' if wariant else ''), '    '), end='')
print('}\n')
print(wpis('Safe graphics mode  ·  Bezpieczna grafika', 'safe', 'nomodeset'))
