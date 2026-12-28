"""Obliczenia MistFoto: wczytanie zdjecia, korekty, filtry, warstwy rysunku. Bez okien; wszystko liczy Pillow, wiec te same kroki daja podglad i pelny rozmiar."""
import copy, math, os
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

Image.MAX_IMAGE_PIXELS = 400_000_000
ROZ = ('.png', '.jpg', '.jpeg', '.jfif', '.webp', '.gif', '.bmp', '.tif', '.tiff', '.ico', '.avif', '.heic', '.heif', '.svg', '.qoi', '.tga', '.ppm', '.pgm', '.jxl', '.dng', '.cr2', '.nef', '.arw')
KOREKTY = {'jasnosc': 0, 'kontrast': 0, 'nasycenie': 0, 'cieplo': 0, 'cienie': 0, 'swiatla': 0, 'ostrosc': 0, 'winieta': 0}
PUSTY = {'obrot': 0, 'poziom': False, 'pion': False, 'prosto': 0.0, 'kadr': (0.0, 0.0, 1.0, 1.0), 'korekty': dict(KOREKTY), 'filtr': 'brak', 'warstwy': [], 'rozmiar': None}
FILTRY = {'brak': ('Oryginał', {}, None), 'zywy': ('Żywy', {'nasycenie': 38, 'kontrast': 14}, None), 'cieply': ('Ciepły', {'cieplo': 34, 'nasycenie': 10, 'jasnosc': 4}, None), 'chlodny': ('Chłodny', {'cieplo': -34, 'kontrast': 8}, None), 'cb': ('Czarno-biały', {'nasycenie': -100, 'kontrast': 14}, None), 'noir': ('Noir', {'nasycenie': -100, 'kontrast': 48, 'winieta': 45}, None),
          'sepia': ('Sepia', {'nasycenie': -100}, (112, 66, 20, .34)), 'retro': ('Retro', {'nasycenie': -22, 'kontrast': -12, 'cienie': 22, 'winieta': 26}, (255, 170, 90, .12)), 'zachod': ('Zachód', {'cieplo': 26, 'nasycenie': 22}, (255, 94, 58, .13)), 'noc': ('Noc', {'cieplo': -26, 'jasnosc': -12, 'kontrast': 16}, (24, 40, 110, .16)), 'mgla': ('Mgła', {'kontrast': -26, 'jasnosc': 10, 'nasycenie': -16}, (225, 230, 240, .14))}

def wczytaj(p, bok=None):
    """Obraz RGB albo RGBA juz obrocony wedlug danych aparatu. Formaty, ktorych nie zna Pillow (SVG, HEIC, RAW), czyta system."""
    try:
        i = Image.open(p)
        if bok and i.format == 'JPEG': i.draft('RGB', (bok, bok))   # szybkie zmniejszenie juz przy dekodowaniu
        i = ImageOps.exif_transpose(i); prof = i.info.get('icc_profile')
        if prof and i.mode in ('RGB', 'RGBA', 'CMYK'):
            try: import io; from PIL import ImageCms; i = ImageCms.profileToProfile(i, ImageCms.ImageCmsProfile(io.BytesIO(prof)), ImageCms.createProfile('sRGB'), outputMode='RGBA' if i.mode == 'RGBA' else 'RGB')
            except Exception: pass   # uszkodzony profil: kolory zostaja jak w pliku
        i = i.convert('RGBA' if i.mode in ('RGBA', 'LA', 'PA') or 'transparency' in i.info else 'RGB')
    except (OSError, ValueError, SyntaxError):
        import gi; gi.require_version('GdkPixbuf', '2.0'); from gi.repository import GdkPixbuf, GLib
        try: b = GdkPixbuf.Pixbuf.new_from_file_at_scale(p, 2400, 2400, True) if p.lower().endswith('.svg') else GdkPixbuf.Pixbuf.new_from_file(p).apply_embedded_orientation()
        except GLib.Error as e: raise OSError(e.message)
        i = Image.frombuffer('RGBA' if b.get_has_alpha() else 'RGB', (b.get_width(), b.get_height()), b.read_pixel_bytes().get_data(), 'raw', 'RGBA' if b.get_has_alpha() else 'RGB', b.get_rowstride(), 1).copy()
    if bok and max(i.size) > bok: i.thumbnail((bok, bok), Image.Resampling.LANCZOS)
    return i
def klatki(p):
    """Klatki animowanego GIF albo WebP: [(obraz, ms)]; pusta lista dla zwyklego zdjecia."""
    try: i = Image.open(p); n = getattr(i, 'n_frames', 1)
    except (OSError, ValueError): return []
    if n < 2 or i.format not in ('GIF', 'WEBP', 'PNG'): return []
    w = []
    for k in range(min(n, 400)): i.seek(k); f = i.convert('RGBA'); f.thumbnail((1400, 1400)); w.append((f, max(20, int(i.info.get('duration', 100) or 100))))
    return w

def uklad(i, s, z_kadrem=True):
    """Obrot, odbicie, prostowanie i kadr."""
    if s['obrot']: i = i.transpose({90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_90}[s['obrot']])
    if s['poziom']: i = i.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if s['pion']: i = i.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    if s['prosto']:   # powiekszenie zakrywa puste rogi
        a = abs(math.radians(s['prosto'])); w, h = i.size; k = math.cos(a) + math.sin(a) * max(w / h, h / w); i = i.rotate(-s['prosto'], Image.Resampling.BICUBIC); x, y = w * (1 - 1 / k) / 2, h * (1 - 1 / k) / 2; i = i.crop((int(x), int(y), int(w - x), int(h - y))).resize((w, h), Image.Resampling.BICUBIC)
    if z_kadrem and s['kadr'] != (0.0, 0.0, 1.0, 1.0): w, h = i.size; l, t, r, b = s['kadr']; i = i.crop((round(l * w), round(t * h), max(round(l * w) + 1, round(r * w)), max(round(t * h) + 1, round(b * h))))
    return i
def _tony(k):
    """Krzywa jasnosci, kontrastu, cieni i swiatel; osobno dla czerwieni i blekitu dochodzi cieplo."""
    j, c, ci, sw = k['jasnosc'] / 100, k['kontrast'] / 100, k['cienie'] / 100, k['swiatla'] / 100; w = []
    for kan in (1, 0, -1):
        for v in range(256):
            x = v / 255; x = x ** (2 ** (-j * 1.15)); x += ci * .42 * (1 - x) ** 3 * (x + .16) * 2 + sw * .42 * x ** 3 * (1.16 - x); x = (x - .5) * (1 + c * (1.15 if c > 0 else .75)) + .5; x *= 1 + kan * k['cieplo'] / 100 * .24; w.append(max(0, min(255, round(x * 255))))
    return w
def kolory(i, k, barwa=None):
    alfa = i.getchannel('A') if i.mode == 'RGBA' else None; i = i.convert('RGB')
    if any(k[x] for x in ('jasnosc', 'kontrast', 'cieplo', 'cienie', 'swiatla')): i = i.point(_tony(k))
    if k['nasycenie']: i = ImageEnhance.Color(i).enhance(max(0, 1 + k['nasycenie'] / 100 * (1.3 if k['nasycenie'] > 0 else 1)))
    if barwa: r, g, b, m = barwa; i = Image.blend(i, ImageChops.screen(i, Image.new('RGB', i.size, (r, g, b))) if m < .3 else ImageOps.colorize(i.convert('L'), '#1d1206', '#fff3df', '#a97c50'), 1.0 if m >= .3 else m * 2)
    if k['ostrosc'] > 0: i = i.filter(ImageFilter.UnsharpMask(max(1, max(i.size) / 900), int(k['ostrosc'] * 1.8), 2))
    elif k['ostrosc'] < 0: i = i.filter(ImageFilter.GaussianBlur(-k['ostrosc'] / 100 * max(i.size) / 160))
    if k['winieta']:
        m = Image.radial_gradient('L').resize(i.size, Image.Resampling.BILINEAR).point([round(max(0, (v / 255 - .42) / .58) ** 1.6 * 255 * abs(k['winieta']) / 100 * .9) for v in range(256)]); i = Image.composite(Image.new('RGB', i.size, '#000000' if k['winieta'] > 0 else '#ffffff'), i, m)
    if alfa: i.putalpha(alfa)
    return i
def polacz(k, f):
    """Suwaki i filtr dzialaja razem."""
    d = FILTRY[f][1]; return {x: max(-100, min(100, v + d.get(x, 0))) for x, v in k.items()}, FILTRY[f][2]
def czcionka(px, gruba=True):
    for n in ('/usr/share/fonts/truetype/adwaita/AdwaitaSans-Regular.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(n):
            f = ImageFont.truetype(n, max(6, round(px)))
            try: f.set_variation_by_axes([14, 700 if gruba else 450]) if 'Adwaita' in n else None
            except OSError: pass   # czcionka bez wariantow
            return f
    return ImageFont.load_default(max(6, round(px)))
def warstwy(i, lista):
    """Rysunki, ksztalty, tekst i zamazania; wspolrzedne sa ulamkami szerokosci zdjecia, wiec podglad i pelny rozmiar wygladaja tak samo."""
    if not lista: return i
    i = i.convert('RGBA'); W = i.size[0]; S = 1 if W > 1800 else 2
    for w in lista:
        P = [(x * W, y * W) for x, y in w.get('pkt', [])]; g = w.get('gr', .006) * W
        if w['typ'] == 'zamaz':
            x0, x1, y0, y1 = min(P[0][0], P[-1][0]), max(P[0][0], P[-1][0]), min(P[0][1], P[-1][1]), max(P[0][1], P[-1][1]); b = tuple(round(v) for v in (max(0, x0), max(0, y0), min(W, x1), min(i.size[1], y1)))
            if b[2] - b[0] > 2 and b[3] - b[1] > 2: n = max(1, round(max(b[2] - b[0], b[3] - b[1]) / 9)); c = i.crop(b); m = max(1, round(W / 70)); i.paste(c.resize((max(1, (b[2] - b[0]) // m), max(1, (b[3] - b[1]) // m)), Image.Resampling.BOX).resize(c.size, Image.Resampling.NEAREST), b)
            continue
        if w['typ'] == 'tekst':
            f = czcionka(w['gr'] * W); d = ImageDraw.Draw(i); ob = max(1, round(w['gr'] * W / 16)) if w.get('obrys') else 0; d.multiline_text(P[0], w['tekst'], font=f, fill=w['kolor'], stroke_width=ob, stroke_fill='#000000' if ImageDraw.ImageColor.getrgb(w['kolor'])[:3] > (128, 128, 128) else '#ffffff', spacing=w['gr'] * W * .2, anchor='mm', align='center'); continue
        # ksztalt na osobnej warstwie w podwojnym rozmiarze: gladkie krawedzie i rowna przezroczystosc zakreslacza
        xs, ys = [p[0] for p in P], [p[1] for p in P]; z = g * 5 + 4; b = (int(max(0, min(xs) - z)), int(max(0, min(ys) - z)), int(min(W, max(xs) + z)) + 1, int(min(i.size[1], max(ys) + z)) + 1)
        if b[2] <= b[0] or b[3] <= b[1]: continue
        m = Image.new('L', ((b[2] - b[0]) * S, (b[3] - b[1]) * S), 0); d = ImageDraw.Draw(m); Q = [((x - b[0]) * S, (y - b[1]) * S) for x, y in P]; gg = max(1, round(g * S)); r = gg / 2
        if w['typ'] in ('pioro', 'zakreslacz'):
            if len(Q) > 1: d.line(Q, 255, gg, 'curve')
            for q in (Q[0], Q[-1]): d.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), 255)
        else:
            (x0, y0), (x1, y1) = Q[0], Q[-1]; pr = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            if w['typ'] == 'prostokat': d.rounded_rectangle(pr, gg * 1.4, outline=255, width=gg)
            elif w['typ'] == 'elipsa': d.ellipse(pr, outline=255, width=gg)
            else:   # strzalka albo linia
                a = math.atan2(y1 - y0, x1 - x0); L = gg * 4.2 if w['typ'] == 'strzalka' else 0; kx, ky = x1 - math.cos(a) * L * .7, y1 - math.sin(a) * L * .7; d.line([(x0, y0), (kx, ky)], 255, gg); d.ellipse((x0 - r, y0 - r, x0 + r, y0 + r), 255)
                if L: d.polygon([(x1, y1)] + [(x1 - math.cos(a + o) * L, y1 - math.sin(a + o) * L) for o in (.46, -.46)], 255)
        m = m.resize((b[2] - b[0], b[3] - b[1]), Image.Resampling.LANCZOS)
        if w['typ'] == 'zakreslacz': m = m.point([v * 2 // 5 for v in range(256)])
        i.paste(Image.new('RGBA', m.size, w['kolor']), b[:2], m)
    return i
def podzial(lista):
    """Ile pierwszych warstw musi trafic do podgladu: zamazanie zmienia tez to, co jest pod nim. Reszte plotno rysuje samo, ostro przy kazdym powiekszeniu."""
    return next((k + 1 for k in range(len(lista) - 1, -1, -1) if lista[k]['typ'] == 'zamaz'), 0)
def zloz(i, s, z_kadrem=True, ile=None):
    """Pelny przepis: uklad, kolory, warstwy; ile: tylko tyle pierwszych warstw."""
    i = uklad(i, s, z_kadrem); k, b = polacz(s['korekty'], s['filtr'])
    if any(k.values()) or b: i = kolory(i, k, b)
    return warstwy(i, s['warstwy'][:ile]) if z_kadrem else i
def ulepsz(i):
    """Korekty dobrane ze zdjecia: rozklad jasnosci i nasycenie."""
    m = i.convert('RGB').copy(); m.thumbnail((300, 300)); h = m.convert('L').histogram(); n = sum(h); s = 0; lo = hi = None
    for v, x in enumerate(h):
        s += x
        if lo is None and s > n * .01: lo = v
        if hi is None and s > n * .99: hi = v
    sr = sum(v * x for v, x in enumerate(h)) / n; nas = m.convert('HSV').getchannel('S').histogram(); ns = sum(v * x for v, x in enumerate(nas)) / n
    return {**KOREKTY, 'jasnosc': round(max(-30, min(38, (122 - sr) * .42))), 'kontrast': round(max(0, min(32, (255 - ((hi or 255) - (lo or 0))) * .3))), 'nasycenie': round(max(0, min(24, (92 - ns) * .3))), 'cienie': round(max(0, min(26, (70 - sr) * .4))), 'ostrosc': 14}
def zapisz(zrodlo, cel, s, jakosc=93):
    """Pelny rozmiar na dysk; dane o aparacie i dacie zostaja, ale bez obrotu, bo zdjecie jest juz obrocone."""
    i = zloz(wczytaj(zrodlo), s)
    if s['rozmiar']: i = i.resize(s['rozmiar'], Image.Resampling.LANCZOS)
    e = os.path.splitext(cel)[1].lower(); d = {}
    try: x = Image.open(zrodlo).getexif(); x[0x0112] = 1; d['exif'] = x.tobytes() if len(x) and e in ('.jpg', '.jpeg', '.webp') else b''
    except (OSError, ValueError): pass
    if not d.get('exif'): d.pop('exif', None)
    if e in ('.jpg', '.jpeg', '.jfif', '.bmp') and i.mode == 'RGBA': t = Image.new('RGB', i.size, 'white'); t.paste(i, mask=i.getchannel('A')); i = t
    fmt = {'.jpg': 'JPEG', '.jpeg': 'JPEG', '.jfif': 'JPEG', '.png': 'PNG', '.webp': 'WEBP', '.bmp': 'BMP', '.tif': 'TIFF', '.tiff': 'TIFF', '.gif': 'GIF'}.get(e, 'PNG')
    if fmt in ('JPEG', 'WEBP'): d['quality'] = jakosc
    import wersje; wersje.zachowaj(cel); n = cel + '.nowe'; i.save(n, fmt, **d); os.replace(n, cel); return i.size
def zamien(zrodlo, cel):
    """Zdjecie w innym formacie, bez zmian w wygladzie. Ikona .ico jest kwadratowa i ma wszystkie rozmiary, ktorych uzywa Windows."""
    if not cel.lower().endswith('.ico'): return zapisz(zrodlo, cel, PUSTY)
    i = wczytaj(zrodlo).convert('RGBA'); k = Image.new('RGBA', (max(i.size),) * 2); k.paste(i, ((k.size[0] - i.size[0]) // 2, (k.size[1] - i.size[1]) // 2)); k.resize((256, 256), Image.Resampling.LANCZOS).save(cel, 'ICO', sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
kopia = copy.deepcopy
