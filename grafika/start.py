"""Ekran ladowania (Plymouth): klatki plynacych fal, napisy i pasek postepu jako gotowe obrazki. Podczas startu nie ma jeszcze czcionek ani karty 3D."""
import math, os, subprocess, sys
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from pliki import krzywe
O = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rootfs-overlay', 'usr', 'share', 'plymouth', 'themes', 'mistos')
KLATEK, W, H = 30, 208, 124

def png(svg, nazwa, w, h): subprocess.run(['rsvg-convert', '-w', str(w), '-h', str(h), '-o', os.path.join(O, nazwa)], input=svg.encode(), check=True)
def fala(k):
    """Trzy linie jak w logo; kazda plynie w swoim tempie, a po KLATEK klatkach wszystko wraca do poczatku."""
    t = 2 * math.pi * k / KLATEK; s = ''
    for i, (kr, faza, amp) in enumerate(((1.0, 0.0, 9.5), (.66, 1.1, 10.5), (.36, 2.3, 9.0))):
        y0 = 30 + 32 * i; P = []
        for x in range(14, W - 13, 3):
            u = (x - 14) / (W - 28); P.append((x, y0 - amp * math.sin(2 * math.pi * 1.12 * u - t + faza) - 2.6 * math.sin(2 * math.pi * 2.1 * u - 2 * t + faza)))
        s += f'<path d="M{P[0][0]} {P[0][1]:.2f}' + ''.join(f'L{x} {y:.2f}' for x, y in P[1:]) + f'" fill="none" stroke="url(#g)" stroke-opacity="{kr}" stroke-width="12.5" stroke-linecap="round" stroke-linejoin="round"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="0"><stop offset="0" stop-color="#ffffff"/><stop offset=".55" stop-color="#e9ecf2"/><stop offset="1" stop-color="#b9c0cc"/></linearGradient></defs>{s}</svg>'
def napis(f, t, wys, kolor, nazwa, odstep=0):
    """Napis z zapasem na ogonki; szerokosc wynika z tekstu."""
    h, cm = f['hmtx'], f.getBestCmap(); em = f['head'].unitsPerEm; sz = (sum(h[cm[ord(z)]][0] + odstep for z in t)) * wys / em; w, hh = math.ceil(sz) + 8, math.ceil(wys * 1.5); g = f.getGlyphSet()
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    p = SVGPathPen(g, lambda v: f'{v:.2f}'); x = 4; k = wys / em
    for z in t: g[cm[ord(z)]].draw(TransformPen(p, (k, 0, 0, -k, x, wys * 1.08))); x += (h[cm[ord(z)]][0] + odstep) * k
    png(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {hh}"><path d="{p.getCommands()}" fill="{kolor}"/></svg>', nazwa, w, hh)

NAPISY = {'start': ('Uruchamianie', 'Starting'), 'chwila': ('Jeszcze chwila', 'Almost there'), 'dluzej': ('Na wolnym dysku to może potrwać dłużej', 'This can take longer on a slow disk'), 'koniec': ('Zamykanie', 'Shutting down'), 'restart': ('Ponowne uruchamianie', 'Restarting'), 'aktualizacja': ('Instaluję aktualizacje. Nie wyłączaj komputera', 'Installing updates. Do not turn off your computer'), 'haslo': ('Wpisz hasło do dysku i naciśnij Enter', 'Enter the disk password and press Enter')}
if __name__ == '__main__':
    os.makedirs(O, exist_ok=True); [os.remove(os.path.join(O, x)) for x in os.listdir(O) if x.endswith('.png')]; zr = sys.argv[1]
    G = lambda w: instantiateVariableFont(TTFont(zr), {'wght': w, 'opsz': 32}); gruby, zwykly = G(650), G(450)
    for k in range(KLATEK): png(fala(k), f'fala{k}.png', W, H)
    napis(gruby, 'MistOS', 46, '#f5f5f7', 'nazwa.png', -26)
    for n, (pl, en) in NAPISY.items(): napis(zwykly, pl, 19, '#a4a7af', f'{n}-pl.png'); napis(zwykly, en, 19, '#a4a7af', f'{n}-en.png')
    png('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 6"><rect width="300" height="6" rx="3" fill="#ffffff" fill-opacity=".13"/></svg>', 'tor.png', 300, 6)
    png('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 6 6"><circle cx="3" cy="3" r="3" fill="#f5f5f7"/></svg>', 'koniec-paska.png', 6, 6)
    png('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2 6"><rect width="2" height="6" fill="#f5f5f7"/></svg>', 'pasek.png', 2, 6)
    png('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14"><circle cx="7" cy="7" r="6" fill="#f5f5f7"/></svg>', 'kropka.png', 14, 14)
    png('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 50"><rect x=".7" y=".7" width="338.600" height="48.600" rx="15" fill="#ffffff" fill-opacity=".08" stroke="#ffffff" stroke-opacity=".20" stroke-width="1.400"/></svg>', 'pole.png', 340, 50)
    print('ekran startowy:', len(os.listdir(O)), 'plikow', sum(os.path.getsize(os.path.join(O, x)) for x in os.listdir(O)) // 1024, 'KB')
