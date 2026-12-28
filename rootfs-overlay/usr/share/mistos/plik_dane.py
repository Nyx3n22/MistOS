"""Co da sie powiedziec o pliku: skad jest, jak czesto otwierany, na jakim dysku i co ma w srodku. Bez okien."""
import html, json, os, plistlib, re, subprocess, tarfile, zipfile
from gi.repository import Gio, GLib
from tlumaczenia import _

def xattr(p, n):
    try: return os.getxattr(p, 'user.' + n).decode('utf-8', 'replace').strip('\0')
    except OSError: return ''
def meta(p, n):
    try: w = Gio.File.new_for_path(p).query_info('metadata::' + n, 0, None).get_attribute_as_string('metadata::' + n) or ''
    except GLib.Error: return ''
    return w.replace('\\n', '\n')
def ustaw_meta(p, n, w):
    f = Gio.File.new_for_path(p); f.set_attribute_string('metadata::' + n, w, 0, None) if w else f.set_attribute('metadata::' + n, Gio.FileAttributeType.INVALID, None, 0, None)
def pochodzenie(p):
    """Adres, z ktorego przegladarka pobrala plik."""
    return xattr(p, 'xdg.origin.url') or meta(p, 'download-uri')
def adres(p):
    """Skrot do strony: .url (Windows), .webloc (Mac) albo .desktop typu Link. Zwraca adres."""
    e = os.path.splitext(p)[1].lower()
    try:
        if e in ('.url', '.desktop'): t = open(p, encoding='utf-8', errors='replace').read(65536); m = re.search(r'(?m)^URL(?:\[\$e\])?=(.+)$', t); return m[1].strip() if m and (e == '.url' or re.search(r'(?m)^Type=Link', t)) else ''
        if e == '.webloc': return str(plistlib.load(open(p, 'rb')).get('URL', ''))
    except (OSError, ValueError): pass
    return ''
def zmien_adres(p, n):
    e = os.path.splitext(p)[1].lower()
    if e == '.webloc': plistlib.dump({'URL': n}, open(p, 'wb')); return
    t = open(p, encoding='utf-8', errors='replace').read(); t = re.sub(r'(?m)^(URL(?:\[\$e\])?=).*$', lambda m: m[1] + n, t, count=1)
    with open(p, 'w', encoding='utf-8') as f: f.write(t)
def wizyty(url):
    """Ile razy MistWeb otwieral te strone."""
    import sqlite3
    b = os.path.join(GLib.get_user_data_dir(), 'mistos', 'web', 'dane.db')
    try: c = sqlite3.connect(f'file:{b}?mode=ro', uri=True); r = c.execute('select sum(ile), max(ost) from historia where rtrim(url, "/") = rtrim(?, "/")', (url,)).fetchone(); c.close(); return (r[0] or 0, r[1]) if r else (0, None)
    except sqlite3.Error: return 0, None
def otwarcia(p):
    """(ile razy, kiedy ostatnio, [programy]) wedlug spisu ostatnio uzywanych plikow, ktory prowadza programy."""
    import xml.etree.ElementTree as E; f = os.path.join(GLib.get_user_data_dir(), 'recently-used.xbel'); u = GLib.filename_to_uri(os.path.abspath(p))
    try: d = E.parse(f).getroot()
    except (OSError, E.ParseError): return 0, None, []
    for b in d.iter('bookmark'):
        if b.get('href') != u: continue
        a = [x for x in b.iter('{http://www.freedesktop.org/standards/desktop-bookmarks}application')]; t = GLib.DateTime.new_from_iso8601(b.get('visited') or '', None)
        return sum(int(x.get('count') or 1) for x in a), t.to_unix() if t else None, [x.get('name') for x in a]
    return 0, None, []
def dysk(p):
    """Nazwa dysku, system plikow i wolne miejsce."""
    try: i = Gio.File.new_for_path(p).query_filesystem_info('filesystem::*', None)
    except GLib.Error: return ''
    ost, naz = '', ''
    for l in open('/proc/self/mounts', encoding='utf-8', errors='replace'):
        z, m = l.split()[:2]; m = m.encode().decode('unicode_escape')
        if (os.path.realpath(p) + '/').startswith(m.rstrip('/') + '/') and len(m) >= len(ost): ost, naz = m, z
    return ' · '.join(x for x in ((_('Dysk systemowy') if ost == '/' else os.path.basename(ost)), naz if naz.startswith('/dev/') else '', i.get_attribute_string('filesystem::type') or '', _('wolne {}').format(GLib.format_size(i.get_attribute_uint64('filesystem::free')))) if x)
def uzywaja(p):
    """Programy, ktore maja teraz ten plik otwarty."""
    c, w = os.path.realpath(p), []
    for i in os.listdir('/proc'):
        if not i.isdigit() or i == str(os.getpid()): continue
        try:
            if any(os.readlink(f'/proc/{i}/fd/{d}') == c for d in os.listdir(f'/proc/{i}/fd')): w.append(open(f'/proc/{i}/comm', encoding='utf-8').read().strip())
        except OSError: pass   # cudzy proces albo wlasnie sie skonczyl
    return list(dict.fromkeys(w))
def rozpoznany(p): return subprocess.run(['file', '-b', '--', p], capture_output=True, text=True, errors='replace').stdout.strip().split(', baseline')[0][:160]

def czas(s): s = int(round(s)); return f'{s // 3600}:{s // 60 % 60:02}:{s % 60:02}' if s >= 3600 else f'{s // 60}:{s % 60:02}'
def tekst(p):
    if os.path.getsize(p) > 20_000_000: return []
    b = open(p, 'rb').read()
    try: t, k = b.decode('utf-8-sig' if b[:3] == b'\xef\xbb\xbf' else 'utf-8'), 'UTF-8' + (' (BOM)' if b[:3] == b'\xef\xbb\xbf' else '')
    except UnicodeDecodeError: t, k = b.decode('cp1250', 'replace'), 'Windows-1250'
    s = len(re.findall(r'\w+', t)); w = [(_('Wiersze, słowa, znaki'), f'{len(t.splitlines())} · {s} · {len(t)}'), (_('Kodowanie'), k + ' · ' + (_('końce wierszy Windows (CRLF)') if b'\r\n' in b else _('końce wierszy Linux (LF)')))]
    if s > 250: w.append((_('Czas czytania'), _('około {} min').format(max(1, round(s / 200)))))
    return w
def zdjecie(p):
    from PIL import Image, ExifTags
    try: i = Image.open(p)
    except (OSError, ValueError): return []
    w = [(_('Wymiary'), f'{i.size[0]} × {i.size[1]} px · {i.size[0] * i.size[1] / 1e6:.1f} Mpx'), (_('Kolory'), {'RGB': _('Pełne'), 'RGBA': _('Pełne, z przezroczystością'), 'L': _('Odcienie szarości'), 'P': _('Paleta'), 'CMYK': _('Do druku (CMYK)')}.get(i.mode, i.mode))]
    if getattr(i, 'n_frames', 1) > 1: w.append((_('Klatki'), str(i.n_frames)))
    if i.info.get('dpi'): w.append((_('Rozdzielczość druku'), f'{round(float(i.info["dpi"][0]))} dpi'))
    try: x = i.getexif(); y = {**{ExifTags.TAGS.get(k): v for k, v in x.items()}, **{ExifTags.TAGS.get(k): v for k, v in x.get_ifd(0x8769).items()}}; gps = x.get_ifd(0x8825)
    except (OSError, ValueError, AttributeError): return w
    if y.get('Model'): w.append((_('Aparat'), ' '.join(dict.fromkeys(f'{y.get("Make") or ""} {y["Model"]}'.replace('\0', '').split()))))
    if y.get('DateTimeOriginal') or y.get('DateTime'): w.append((_('Zrobione'), str(y.get('DateTimeOriginal') or y['DateTime']).replace(':', '-', 2)))
    def li(k):
        v = y.get(k)
        try: return float(v[0]) / float(v[1]) if isinstance(v, tuple) else float(v or 0)
        except (TypeError, ValueError, ZeroDivisionError): return 0
    nas, prz, og = li('ExposureTime'), li('FNumber'), li('FocalLength'); u = [f'1/{round(1 / nas)} s' if 0 < nas < 1 else f'{nas:g} s' if nas else '', f'f/{prz:.1f}' if prz else '', f'ISO {y["ISOSpeedRatings"]}' if y.get('ISOSpeedRatings') else '', f'{og:.0f} mm' if og else '']
    if any(u): w.append((_('Ustawienia aparatu'), ' · '.join(z for z in u if z)))
    if gps.get(2) and gps.get(4):
        s = lambda t: float(t[0]) + float(t[1]) / 60 + float(t[2]) / 3600; a, b = s(gps[2]) * (-1 if gps.get(1) == 'S' else 1), s(gps[4]) * (-1 if gps.get(3) == 'W' else 1); w.append((_('Miejsce zrobienia'), f'{a:.5f}, {b:.5f}'))
    return w
def media(p):
    try: d = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', '--', p], capture_output=True, text=True, timeout=20).stdout or '{}')
    except (OSError, ValueError, subprocess.TimeoutExpired): return []
    f, w = d.get('format', {}), []; tg = {k.lower(): v for k, v in (f.get('tags') or {}).items()}
    if f.get('duration'): w.append((_('Długość'), czas(float(f['duration']))))
    for s in d.get('streams', []):
        if s.get('codec_type') == 'video' and not (s.get('disposition') or {}).get('attached_pic'):
            a, _x, b = (s.get('avg_frame_rate') or '0/1').partition('/'); kl = float(a) / float(b or 1) if float(b or 1) else 0; w.append((_('Obraz'), f'{s.get("width")} × {s.get("height")}' + (f' · {kl:.0f} ' + _('klatek/s') if kl else '') + f' · {str(s.get("codec_name")).upper()}'))
        elif s.get('codec_type') == 'audio': w.append((_('Dźwięk'), f'{str(s.get("codec_name")).upper()} · {int(s.get("sample_rate") or 0) / 1000:g} kHz · ' + {1: 'mono', 2: 'stereo'}.get(s.get('channels'), f'{s.get("channels")} ' + _('kanałów'))))
    if f.get('bit_rate'): w.append((_('Jakość'), f'{int(f["bit_rate"]) // 1000} kb/s'))
    return w + [(n, tg[k]) for k, n in (('title', _('Tytuł')), ('artist', _('Wykonawca')), ('album', _('Album')), ('date', _('Rok'))) if tg.get(k)]
def biurowy(p):
    w = []
    try:
        with zipfile.ZipFile(p) as z:
            t = ''.join(z.read(n).decode('utf-8', 'replace') for n in ('docProps/core.xml', 'docProps/app.xml', 'meta.xml') if n in z.namelist())
    except (OSError, zipfile.BadZipFile): return []
    def tag(*n): m = next((m for x in n if (m := re.search(rf'<{x}[^>]*>([^<]+)</', t))), None); return html.unescape(m[1]).strip() if m else ''
    def atr(n): m = re.search(rf'meta:{n}="(\d+)"', t); return m[1] if m else ''
    for n, x in ((_('Tytuł'), tag('dc:title')), (_('Autor'), tag('dc:creator', 'meta:initial-creator')), (_('Strony'), tag('Pages') or atr('page-count')), (_('Slajdy'), tag('Slides')), (_('Słowa'), tag('Words') or atr('word-count')), (_('Ostatnio zmienił'), tag('cp:lastModifiedBy'))):
        if x: w.append((n, x))
    return w
def archiwum(p):
    try:
        if zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z: i = z.infolist(); n, r, h = len([x for x in i if not x.is_dir()]), sum(x.file_size for x in i), any(x.flag_bits & 1 for x in i)
        elif tarfile.is_tarfile(p):
            with tarfile.open(p) as z: i = z.getmembers(); n, r, h = len([x for x in i if x.isfile()]), sum(x.size for x in i), False
        else: return []
    except (OSError, zipfile.BadZipFile, tarfile.TarError, EOFError): return []
    return [(_('W środku'), _('Pliki: {} · po rozpakowaniu {}').format(n, GLib.format_size(r)))] + ([(_('Hasło'), _('Archiwum jest zabezpieczone hasłem'))] if h else [])
def srodek(p, typ):
    """Szczegoly zalezne od rodzaju pliku."""
    e = os.path.splitext(p)[1].lower()
    if typ.startswith('image/') and e != '.svg': return zdjecie(p)
    if typ.startswith(('video/', 'audio/')): return media(p)
    if e in ('.docx', '.xlsx', '.pptx', '.odt', '.ods', '.odp'): return biurowy(p)
    if e in ('.zip', '.jar', '.apk', '.tar', '.gz', '.tgz', '.xz', '.txz', '.bz2'): return archiwum(p)
    if e == '.pdf': d = open(p, 'rb').read(60_000_000); n = max([int(x) for x in re.findall(rb'/Count\s+(\d+)', d)] or [len(re.findall(rb'/Type\s*/Page[^s]', d))]); return ([(_('Strony'), str(n))] if n else []) + [(_('Wersja PDF'), d[5:8].decode('ascii', 'replace'))]
    if Gio.content_type_is_a(typ, 'text/plain'): return tekst(p)
    return []
