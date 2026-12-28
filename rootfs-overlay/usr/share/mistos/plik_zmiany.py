"""Zmiany w plikach dla okna Wlasciwosci: etykiety, ocena, blokada, dane w srodku pliku, szyfrowanie, prawa i zgodnosc. Bez okien."""
import grp, json, os, pwd, re, shutil, stat, struct, subprocess, tempfile, zipfile, zlib
from gi.repository import Gio, GLib
import wersje
from tlumaczenia import _

# ---------------------------------------------------------------- etykiety i ocena (te same atrybuty czyta KDE)
KOLORY = (('Red', _('Czerwona'), '#e5484d'), ('Orange', _('Pomarańczowa'), '#f0883e'), ('Yellow', _('Żółta'), '#e8b931'), ('Green', _('Zielona'), '#3fb56b'), ('Blue', _('Niebieska'), '#3b82f6'), ('Purple', _('Fioletowa'), '#9b6cf0'), ('Gray', _('Szara'), '#8b8f98'))
def xattr(p, n):
    try: return os.getxattr(p, 'user.' + n).decode('utf-8', 'replace').strip('\0')
    except OSError: return ''
def ustaw_xattr(p, n, w):
    """Zapis w samym pliku: idzie razem z nim przy kopiowaniu i zmianie nazwy. Pusta wartosc usuwa."""
    if w: os.setxattr(p, 'user.' + n, w.encode('utf-8'))
    else:
        try: os.removexattr(p, 'user.' + n)
        except OSError as e:
            if e.errno not in (61, 95): raise   # brak atrybutu
def etykiety(p): return [x.strip() for x in xattr(p, 'xdg.tags').split(',') if x.strip()]
def ustaw_etykiety(p, e):
    ustaw_xattr(p, 'xdg.tags', ','.join(dict.fromkeys(x.replace(',', ' ').strip() for x in e if x.strip())))
    try: os.utime(os.path.dirname(p))   # Pliki odswiezaja kropki przy nazwie
    except OSError: pass
def ocena(p): w = xattr(p, 'baloo.rating'); return min(10, int(w)) // 2 if w.isdigit() else 0
def ustaw_ocene(p, n): ustaw_xattr(p, 'baloo.rating', str(n * 2) if n else '')
def z_etykieta(e, stop, ile=2000):
    """Pliki w katalogu domowym z ta etykieta."""
    w = []
    for r, d, f in os.walk(GLib.get_home_dir()):
        if stop(): return w
        d[:] = [x for x in d if not x.startswith('.')]
        for x in d + f:
            if e in etykiety(os.path.join(r, x)): w.append(os.path.join(r, x))
            if len(w) >= ile: return w
    return w
def folder_etykiety(e, pliki):
    """Folder ze skrotami do plikow z etykieta, do obejrzenia w Plikach."""
    k = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'etykiety', next((n for i, n, _c in KOLORY if i == e), e).replace('/', ' ')); shutil.rmtree(k, ignore_errors=True); os.makedirs(k)
    for p in pliki:
        b, x = os.path.splitext(os.path.basename(p)); c = os.path.join(k, b + x); n = 2
        while os.path.lexists(c): c = os.path.join(k, f'{b} ({n}){x}'); n += 1
        os.symlink(p, c)
    return k

# ---------------------------------------------------------------- blokada i sciskanie
def zablokowany(p):
    """True/False, albo None, gdy dysk tego nie obsluguje."""
    r = subprocess.run(['lsattr', '-d', '--', p], capture_output=True, text=True, errors='replace'); return 'i' in r.stdout.split(' ')[0] if r.returncode == 0 and r.stdout else None
def zablokuj(p, tak):
    r = subprocess.run(['pkexec', '/usr/lib/mistos/plik-prawa', 'zablokuj' if tak else 'odblokuj', p], capture_output=True, text=True, errors='replace')
    if r.returncode: raise OSError((r.stderr or _('Nie podano hasła administratora.')).strip().splitlines()[-1])
def przejmij(p):
    r = subprocess.run(['pkexec', '/usr/lib/mistos/plik-prawa', 'przejmij', p], capture_output=True, text=True, errors='replace')
    if r.returncode: raise OSError((r.stderr or _('Nie podano hasła administratora.')).strip().splitlines()[-1])
def scisniety(p):
    """Tylko Btrfs sciska pojedyncze pliki. None: ten dysk nie umie."""
    r = subprocess.run(['btrfs', 'property', 'get', '--', p, 'compression'], capture_output=True, text=True) if shutil.which('btrfs') and _typ_fs(p) == 'btrfs' else None; return None if r is None or r.returncode else bool(r.stdout.strip())
def scisnij(p, tak): subprocess.run(['btrfs', 'property', 'set', '--', p, 'compression', 'zstd' if tak else ''], check=True, capture_output=True); tak and subprocess.run(['btrfs', 'filesystem', 'defragment', *(['-r'] if os.path.isdir(p) else []), '-czstd', '--', p], capture_output=True)
def _typ_fs(p):
    try: return Gio.File.new_for_path(p).query_filesystem_info('filesystem::type', None).get_attribute_string('filesystem::type') or ''
    except GLib.Error: return ''

# ---------------------------------------------------------------- prawa
def ludzie(): return [u for u in pwd.getpwall() if 1000 <= u.pw_uid < 60000]
def moje_grupy():
    w = []
    for g in sorted(set(os.getgroups() + [os.getgid()])):
        try: w.append((g, grp.getgrgid(g)[0]))
        except KeyError: pass   # grupa z innego komputera
    return w
def dodatkowe(p):
    """Dodatkowe osoby z dostepem (ACL): [(osoba, 'r'|'rw'|...)]."""
    r = subprocess.run(['getfacl', '-cp', '--', p], capture_output=True, text=True, errors='replace') if shutil.which('getfacl') else None
    return [(m[1], m[2].replace('-', '')) for l in (r.stdout.splitlines() if r else []) if (m := re.match(r'user:([^:]+):([rwx-]{3})', l))]
def ustaw_dodatkowe(p, kto, ile):
    """ile: 0 nic, 1 czytac, 2 czytac i zmieniac."""
    x = 'X' if os.path.isdir(p) or os.stat(p).st_mode & 0o100 else ''; a = ['-x', f'u:{kto}'] if not ile else ['-m', f'u:{kto}:' + ('r' if ile == 1 else 'rw') + x]
    r = subprocess.run(['setfacl', *(['-R'] if os.path.isdir(p) else []), *a, '--', p], capture_output=True, text=True, errors='replace')
    if r.returncode: raise OSError(r.stderr.strip()[-200:])
def na_zawartosc(p, stop):
    """Te same prawa co folder dla wszystkiego w srodku; prawo uruchamiania pliki zachowuja swoje. Zwraca (zmienione, pominiete)."""
    m = stat.S_IMODE(os.stat(p).st_mode) & 0o777; n = z = 0
    for r, d, f in os.walk(p):
        for x in d + f:
            if stop(): return n, z
            c = os.path.join(r, x)
            if os.path.islink(c): continue
            try: s = os.stat(c).st_mode; os.chmod(c, m if stat.S_ISDIR(s) else m & 0o666 | s & 0o111); n += 1
            except OSError: z += 1
    return n, z

# ---------------------------------------------------------------- dane w srodku pliku
OBRAZY, MEDIA, BIURO = ('.jpg', '.jpeg', '.jfif', '.png', '.webp', '.tif', '.tiff'), ('.mp3', '.flac', '.ogg', '.oga', '.opus', '.m4a', '.wav', '.mp4', '.m4v', '.mov', '.mkv', '.webm'), ('.docx', '.xlsx', '.pptx', '.odt', '.ods', '.odp')
POLA = {'title': _('Tytuł'), 'artist': _('Wykonawca'), 'album': _('Album'), 'date': _('Rok'), 'genre': _('Gatunek'), 'track': _('Numer utworu'), 'comment': _('Komentarz')}
POLA_BIURO = {'title': _('Tytuł'), 'creator': _('Autor'), 'subject': _('Temat'), 'keywords': _('Słowa kluczowe'), 'description': _('Komentarz')}
def _podmien(p, t):
    """Nowa tresc na miejsce starej; stara zostaje w zakladce Wersje. Prawa, etykiety i notatki zostaja."""
    wersje.zachowaj(p); shutil.copymode(p, t)
    for n in os.listxattr(p):
        try: os.setxattr(t, n, os.getxattr(p, n))
        except OSError: pass   # atrybut systemowy
    os.replace(t, p)
def _obok(p): h, t = tempfile.mkstemp(suffix=os.path.splitext(p)[1].lower(), prefix='.mistos-', dir=os.path.dirname(p)); os.close(h); return t
def _ffmpeg(p, *a):
    t = _obok(p)
    try:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'file:' + p, '-map', '0', '-c', 'copy', *a, 'file:' + t], capture_output=True, text=True, errors='replace', stdin=subprocess.DEVNULL)
        if r.returncode or not os.path.getsize(t): raise OSError(r.stderr.strip()[-300:] or _('Tego pliku nie da się zapisać.'))
        _podmien(p, t)
    finally:
        if os.path.exists(t): os.remove(t)
def pola(p):
    """Dane, ktore mozna zmienic: {klucz: (napis, wartosc)}."""
    e = os.path.splitext(p)[1].lower()
    if e in MEDIA:
        d = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', '--', p], capture_output=True, text=True, errors='replace', timeout=20).stdout or '{}')
        if not d.get('format'): return {}
        t = {}; [t.update({k.lower(): v for k, v in (x.get('tags') or {}).items()}) for x in [*(d.get('streams') or [])[:1], d['format']]]; film = any(s.get('codec_type') == 'video' and not (s.get('disposition') or {}).get('attached_pic') for s in d.get('streams', []))
        return {k: (n, t.get(k, '')) for k, n in POLA.items() if not film or k in ('title', 'date', 'comment')}
    if e in BIURO:
        x = _biuro_xml(p)[1]; return {k: (n, _odkoduj(m[1]) if (m := re.search(_wzor(e, k), x, re.S)) else '') for k, n in POLA_BIURO.items()} if x else {}
    return {}
def _odkoduj(t): import html; return html.unescape(t)
def _koduj(t): return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
def _znacznik(e, k): return ('cp:keywords' if k == 'keywords' else 'dc:' + k) if e in ('.docx', '.xlsx', '.pptx') else {'keywords': 'meta:keyword', 'creator': 'meta:initial-creator'}.get(k, 'dc:' + k)
def _wzor(e, k): z = _znacznik(e, k); return rf'<{z}(?:\s[^>]*)?>(.*?)</{z}>'
def _biuro_xml(p):
    n = 'docProps/core.xml' if os.path.splitext(p)[1].lower() in ('.docx', '.xlsx', '.pptx') else 'meta.xml'
    try:
        with zipfile.ZipFile(p) as z: return n, z.read(n).decode('utf-8') if n in z.namelist() else ''
    except (OSError, zipfile.BadZipFile, UnicodeDecodeError): return n, ''
def _biuro_zapisz(p, zmiany):
    """Kopia archiwum z podmienionymi plikami: {nazwa: tresc albo None, zeby usunac}."""
    t = _obok(p)
    try:
        with zipfile.ZipFile(p) as a, zipfile.ZipFile(t, 'w', zipfile.ZIP_DEFLATED) as b:
            for i in a.infolist():   # kolejnosc i sposob zapisu (mimetype w ODT bez sciskania) zostaja
                if i.filename in zmiany and zmiany[i.filename] is None: continue
                b.writestr(i, zmiany[i.filename].encode('utf-8') if i.filename in zmiany else a.read(i.filename), compress_type=i.compress_type)
        _podmien(p, t)
    finally:
        if os.path.exists(t): os.remove(t)
def zapisz_pola(p, w):
    e = os.path.splitext(p)[1].lower()
    if e in MEDIA: _ffmpeg(p, '-map_metadata', '0', *(['-map_metadata:s:a', '0:s:a'] if e in ('.ogg', '.oga', '.opus') else []), *[x for k, v in w.items() for x in (('-metadata:s:a:0' if e in ('.ogg', '.oga', '.opus') else '-metadata'), f'{k}={v}')], *(['-id3v2_version', '3'] if e == '.mp3' else [])); return
    n, x = _biuro_xml(p)
    for k, v in w.items():
        z, v = _znacznik(e, k), _koduj(v)
        if re.search(_wzor(e, k), x, re.S): x = re.sub(_wzor(e, k), lambda _m: f'<{z}>{v}</{z}>', x, count=1, flags=re.S)
        elif re.search(rf'<{z}\s*/>', x): x = re.sub(rf'<{z}\s*/>', lambda _m: f'<{z}>{v}</{z}>', x, count=1)
        elif v: kon = '</cp:coreProperties>' if e in ('.docx', '.xlsx', '.pptx') else '</office:meta>'; x = x.replace(kon, f'<{z}>{v}</{z}>{kon}')
    _biuro_zapisz(p, {n: x})
def osobiste(p):
    """Co w pliku moze zdradzic wlasciciela. Pusta lista: nic nie ma albo tego typu nie umiemy czyscic."""
    e, w = os.path.splitext(p)[1].lower(), []
    if e in OBRAZY:
        from PIL import Image, ExifTags
        try:
            with Image.open(p) as i:
                x = i.getexif(); y = {ExifTags.TAGS.get(k): v for k, v in x.items()}; s = x.get_ifd(0x8769)
                if x.get_ifd(0x8825): w.append(_('miejsce zrobienia'))
                if y.get('Make') or y.get('Model') or s.get(0xA431): w.append(_('aparat i jego numer'))
                if y.get('DateTime') or s.get(0x9003): w.append(_('data zrobienia'))
                if y.get('Artist') or y.get('Copyright') or y.get('XPAuthor'): w.append(_('autor'))
                if i.info.get('xmp') or i.info.get('comment') or i.info.get('photoshop') or getattr(i, 'text', None): w.append(_('opisy i historia zmian'))
        except (OSError, ValueError, SyntaxError): return []
    elif e in MEDIA:
        try: d = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', '--', p], capture_output=True, text=True, errors='replace', timeout=20).stdout or '{}')
        except (ValueError, subprocess.TimeoutExpired): return []
        t = {k.lower() for x in [d.get('format', {}), *d.get('streams', [])] for k in (x.get('tags') or {})} - {'encoder', 'major_brand', 'minor_version', 'compatible_brands', 'handler_name', 'vendor_id', 'language', 'duration'}
        if any('location' in x or 'gps' in x for x in t): w.append(_('miejsce nagrania'))
        if 'creation_time' in t or 'date' in t: w.append(_('data nagrania'))
        if any('model' in x or 'make' in x for x in t): w.append(_('model telefonu lub kamery'))
        if t & {'title', 'artist', 'album', 'comment', 'author', 'copyright', 'album_artist', 'genre'}: w.append(_('tytuł, autor i komentarz'))
    elif e in BIURO:
        x = _biuro_xml(p)[1]
        if re.search(r'<(dc:creator|cp:lastModifiedBy|meta:initial-creator)[^>]*>[^<]+<', x): w.append(_('autor'))
        if re.search(r'<(dcterms:created|dcterms:modified|meta:creation-date|dc:date|meta:editing-duration)[^>]*>[^<]+<', x): w.append(_('daty i czas pracy'))
        if re.search(r'<(dc:title|dc:subject|dc:description|cp:keywords|meta:keyword)[^>]*>[^<]+<', x): w.append(_('tytuł i komentarz'))
    return w
def wyczysc(p):
    """Usuwa dane osobiste. Zdjecia JPEG bez utraty jakosci: wycinane sa same bloki z opisem."""
    e = os.path.splitext(p)[1].lower()
    if e in MEDIA: _ffmpeg(p, '-map_metadata', '-1', '-map_metadata:s', '-1', '-fflags', '+bitexact', '-map_chapters', '0'); return
    if e in BIURO:
        n, x = _biuro_xml(p); x = re.sub(r'<(dc:creator|cp:lastModifiedBy|dc:title|dc:subject|dc:description|cp:keywords|cp:category|meta:initial-creator|meta:keyword|meta:printed-by)(\s[^>]*)?>.*?</\1>', '', x, flags=re.S); x = re.sub(r'<(dcterms:created|dcterms:modified|cp:lastPrinted|cp:revision|meta:creation-date|dc:date|meta:editing-duration|meta:editing-cycles|meta:print-date)(\s[^>]*)?>.*?</\1>', '', x, flags=re.S)
        zm = {n: x}
        with zipfile.ZipFile(p) as z:
            if 'docProps/app.xml' in z.namelist(): zm['docProps/app.xml'] = re.sub(r'<(Company|Manager|TotalTime)>.*?</\1>', '', z.read('docProps/app.xml').decode('utf-8', 'replace'), flags=re.S)
        _biuro_zapisz(p, zm); return
    from PIL import Image
    t = _obok(p)
    try:
        if e in ('.jpg', '.jpeg', '.jfif'):
            with Image.open(p) as i: obr = i.getexif().get(0x0112, 1)
            d = open(p, 'rb').read(); w = bytearray(d[:2]); k = 2
            if obr != 1: w += b'\xff\xe1' + struct.pack('>H', 34) + b'Exif\0\0' + b'MM\0*\0\0\0\x08' + struct.pack('>HHHIHHI', 1, 0x0112, 3, 1, obr, 0, 0)   # sam kierunek zdjecia
            while k < len(d) - 3 and d[k] == 0xFF:
                m = d[k + 1]
                if m == 0xDA: w += d[k:]; break
                n = struct.unpack('>H', d[k + 2:k + 4])[0]
                if not (m in (0xE1, 0xED, 0xFE) or m in range(0xE3, 0xEE)) and not (m == 0xE2 and d[k + 4:k + 7] == b'MPF'): w += d[k:k + 2 + n]   # zostaja JFIF, profil kolorow i Adobe
                k += 2 + n
            open(t, 'wb').write(w)
        elif e == '.png':
            d = open(p, 'rb').read(); w = bytearray(d[:8]); k = 8
            while k + 8 <= len(d):
                n = struct.unpack('>I', d[k:k + 4])[0]
                if d[k + 4:k + 8] not in (b'eXIf', b'tEXt', b'zTXt', b'iTXt', b'tIME'): w += d[k:k + 12 + n]
                k += 12 + n
            open(t, 'wb').write(w)
        else:
            with Image.open(p) as i:
                from PIL import ImageOps
                b = ImageOps.exif_transpose(i); [b.info.pop(k, None) for k in ('exif', 'xmp', 'comment', 'photoshop')]; b.save(t, **({'lossless': True, 'quality': 100} if e == '.webp' else {'compression': 'tiff_lzw'}), icc_profile=i.info.get('icc_profile'))
        with Image.open(t) as i: i.load()   # czysty plik musi sie dac otworzyc, zanim zastapi stary
        _podmien(p, t)
    finally:
        if os.path.exists(t): os.remove(t)
EXIF_PL = {'Make': _('Producent aparatu'), 'Model': _('Model'), 'Orientation': _('Obrót'), 'DateTime': _('Zmieniono w programie'), 'DateTimeOriginal': _('Zrobione'), 'DateTimeDigitized': _('Zapisane przez aparat'), 'Artist': _('Autor'), 'Copyright': _('Prawa autorskie'), 'Software': _('Program'), 'ImageDescription': _('Opis'), 'ExposureTime': _('Czas naświetlania (s)'), 'FNumber': _('Przysłona (f/)'), 'ISOSpeedRatings': _('Czułość ISO'), 'FocalLength': _('Ogniskowa (mm)'), 'FocalLengthIn35mmFilm': _('Ogniskowa dla 35 mm'), 'Flash': _('Lampa błyskowa'), 'WhiteBalance': _('Balans bieli'), 'MeteringMode': _('Pomiar światła'), 'ExposureProgram': _('Program ekspozycji'), 'ExposureBiasValue': _('Korekta ekspozycji'), 'LensModel': _('Obiektyw'), 'BodySerialNumber': _('Numer seryjny aparatu'), 'ColorSpace': _('Przestrzeń barw'), 'XResolution': _('Rozdzielczość pozioma'), 'YResolution': _('Rozdzielczość pionowa'), 'ExifVersion': _('Wersja EXIF'), 'GPSLatitude': _('Szerokość geograficzna'), 'GPSLongitude': _('Długość geograficzna'), 'GPSAltitude': _('Wysokość (m)'), 'GPSDateStamp': _('Data z GPS'), 'GPSTimeStamp': _('Godzina z GPS'), 'UserComment': _('Komentarz')}
def exif(p):
    """Wszystkie dane zapisane przez aparat albo program: [(nazwa, wartosc)]."""
    from PIL import Image, ExifTags
    try:
        with Image.open(p) as i:
            x = i.getexif(); w = [(ExifTags.TAGS.get(k, f'0x{k:04x}'), v) for k, v in x.items() if k not in (0x8769, 0x8825, 0xA005)] + [(ExifTags.TAGS.get(k, f'0x{k:04x}'), v) for k, v in x.get_ifd(0x8769).items()] + [(ExifTags.GPSTAGS.get(k, f'GPS {k}'), v) for k, v in x.get_ifd(0x8825).items()] + [(k, v) for k, v in (getattr(i, 'text', None) or {}).items()]
            if i.info.get('icc_profile'):
                from PIL import ImageCms
                import io
                try: w.insert(0, (_('Profil kolorów'), ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(i.info['icc_profile']))).strip()))
                except (ImageCms.PyCMSError, OSError): pass
    except (OSError, ValueError, SyntaxError, AttributeError): return []
    def t(v):
        if isinstance(v, bytes): s = v.strip(b'\0 ').decode('utf-8', 'replace'); return s if s.isprintable() and len(s) < 200 else _('{} bajtów').format(len(v))
        if isinstance(v, tuple) and len(v) == 2 and all(isinstance(x, int) for x in v) and v[1]: return f'1/{round(v[1] / v[0])}' if 0 < v[0] < v[1] else f'{v[0] / v[1]:g}'
        if isinstance(v, tuple): return ' · '.join(f'{float(x):g}' if isinstance(x, (int, float)) or hasattr(x, 'numerator') else str(x) for x in v)[:200]
        return str(v).strip('\0 ')[:200]
    return [(EXIF_PL.get(str(k), str(k)), t(v)) for k, v in w if t(v)]

# ---------------------------------------------------------------- programy Windows, pakiety i czcionki
JEZYKI_PE = {0x0409: 'English', 0x0415: 'Polski', 0x0407: 'Deutsch', 0x040c: 'Français', 0x0419: 'Русский', 0x0411: '日本語', 0x0804: '中文'}
def pe(p):
    """Karta programu Windows: opis, wersje, firma, prawa autorskie, procesor."""
    try:
        with open(p, 'rb') as f:
            d = f.read(4096)
            if d[:2] != b'MZ': return []
            o = struct.unpack('<I', d[60:64])[0]; f.seek(o); h = f.read(264)
            if h[:4] != b'PE\0\0': return []
            mas, ch = struct.unpack('<H', h[4:6])[0], struct.unpack('<H', h[22:24])[0]; pod = struct.unpack('<H', h[24 + 68:24 + 70])[0]; szer = struct.unpack('<H', h[24:26])[0] == 0x20b; net = struct.unpack('<I', h[24 + (112 if szer else 96) + 14 * 8:][:4])[0]
            ile, op = struct.unpack('<H', h[6:8])[0], struct.unpack('<H', h[20:22])[0]; f.seek(o + 24 + op); s = f.read(40 * ile); r = next((struct.unpack('<II', s[k + 16:k + 24]) for k in range(0, len(s) - 39, 40) if s[k:k + 8].rstrip(b'\0') == b'.rsrc'), None); b = b''
            if r: f.seek(r[1]); b = f.read(min(r[0], 80_000_000))
    except (OSError, struct.error): return []
    def tekst(k):
        z = k.encode('utf-16-le') + b'\0\0'; i = b.find(z)
        if i < 0: return ''
        i += len(z); i += -(i - (b.find('VS_VERSION_INFO'.encode('utf-16-le')) - 6)) % 4; j = i
        while j + 1 < len(b) and b[j:j + 2] != b'\0\0' and j - i < 1000: j += 2
        return b[i:j].decode('utf-16-le', 'replace').strip()
    w = [(n, tekst(k)) for n, k in ((_('Opis pliku'), 'FileDescription'), (_('Wersja pliku'), 'FileVersion'), (_('Nazwa produktu'), 'ProductName'), (_('Wersja produktu'), 'ProductVersion'), (_('Firma'), 'CompanyName'), (_('Prawa autorskie'), 'LegalCopyright'), (_('Oryginalna nazwa pliku'), 'OriginalFilename'))]
    i = b.find('Translation'.encode('utf-16-le') + b'\0\0')
    if i > 0: i += 24; i += -(i - (b.find('VS_VERSION_INFO'.encode('utf-16-le')) - 6)) % 4; l = struct.unpack('<H', b[i:i + 2])[0] if i + 2 <= len(b) else 0; l and w.append((_('Język'), JEZYKI_PE.get(l, f'0x{l:04x}')))
    return [(n, t) for n, t in w if t] + [(_('Procesor'), {0x8664: '64-bit (x64)', 0x14c: '32-bit (x86)', 0xaa64: 'ARM64'}.get(mas, hex(mas))), (_('Rodzaj'), (_('Biblioteka') if ch & 0x2000 else {2: _('Program z oknem'), 3: _('Program konsolowy'), 1: _('Sterownik')}.get(pod, _('Program'))) + (' · .NET' if net else ''))]
def deb(p):
    r = subprocess.run(['dpkg-deb', '-f', p, 'Package', 'Version', 'Architecture', 'Maintainer', 'Installed-Size', 'Description'], capture_output=True, text=True, errors='replace').stdout; d = dict(m for m in re.findall(r'(?m)^([\w-]+): (.*)$', r))
    return [(n, d[k] if k != 'Installed-Size' else GLib.format_size(int(d[k]) * 1024)) for k, n in (('Package', _('Pakiet')), ('Version', _('Wersja')), ('Architecture', _('Procesor')), ('Maintainer', _('Autor')), ('Installed-Size', _('Po instalacji')), ('Description', _('Opis'))) if d.get(k)]
def czcionka(p):
    r = subprocess.run(['fc-scan', '-f', '%{family[0]}\t%{style[0]}\t%{fontversion}\t%{foundry}\t%{variable}\n', p], capture_output=True, text=True, errors='replace').stdout.splitlines()
    if not r: return []
    a = (r[0] + '\t\t\t\t').split('\t'); return [(n, t) for n, t in ((_('Rodzina'), a[0]), (_('Odmiana'), a[1] + (f' (+{len(r) - 1})' if len(r) > 1 else '')), (_('Zmienna grubość'), _('Tak') if any('\tTrue' in x for x in r) else '')) if t]
def atrybuty(p):
    try: return [(n, os.getxattr(p, n)[:200].decode('utf-8', 'replace').strip('\0')) for n in os.listxattr(p)]
    except OSError: return []

# ---------------------------------------------------------------- zgodnosc i sposob uruchamiania pliku
def opcje(p):
    try: w = json.loads(xattr(p, 'mistos.uruchamianie') or '{}'); return w if isinstance(w, dict) else {}
    except ValueError: return {}
def ustaw_opcje(p, o): o = {k: v for k, v in o.items() if v}; ustaw_xattr(p, 'mistos.uruchamianie', json.dumps(o, ensure_ascii=False) if o else '')
def srodowisko(t):
    """'A=1 B="dwa slowa"' na slownik; pomija to, co nie jest przypisaniem."""
    import shlex
    try: return dict(x.split('=', 1) for x in shlex.split(t) if re.match(r'[A-Za-z_]\w*=', x))
    except ValueError: return {}
def polecenie(p, pol, o):
    """Polecenie z opcjami z zakladki Uruchamianie: (argumenty, katalog, srodowisko)."""
    import shlex
    try: a = shlex.split(o.get('argumenty', ''))
    except ValueError: a = o['argumenty'].split()
    s = {**os.environ, **srodowisko(o.get('srodowisko', ''))}
    if o.get('karta'): s.update(DRI_PRIME='1', __NV_PRIME_RENDER_OFFLOAD='1', __GLX_VENDOR_LIBRARY_NAME='nvidia') if os.path.exists('/proc/driver/nvidia') else s.update(DRI_PRIME='1')
    return [*(['gamemoderun'] if o.get('gamemode') and shutil.which('gamemoderun') else []), *(['mangohud'] if o.get('fps') and shutil.which('mangohud') else []), *pol, *a], o['katalog'] if os.path.isdir(o.get('katalog', '')) else os.path.dirname(p), s
WINDOWSY = (('', _('Jak w ustawieniach Wine')), ('win11', 'Windows 11'), ('win10', 'Windows 10'), ('win81', 'Windows 8.1'), ('win7', 'Windows 7'), ('vista', 'Windows Vista'), ('winxp64', 'Windows XP'), ('win98', 'Windows 98'))
OKNA = (('', _('Tak jak chce program')), ('640x480', '640 × 480'), ('800x600', '800 × 600'), ('1024x768', '1024 × 768'), ('1280x720', '1280 × 720'), ('1920x1080', '1920 × 1080'))
def wine(p, o):
    """Program Windows z opcjami zgodnosci. Wersje Windows dostaje tylko ten jeden program."""
    k = 'HKCU\\Software\\Wine\\AppDefaults\\' + os.path.basename(p)
    if p.lower().endswith('.exe'):
        if o.get('windows'): subprocess.run(['wine', 'reg', 'add', k, '/v', 'Version', '/d', o['windows'], '/f'], capture_output=True)
        elif o.get('bylo'): subprocess.run(['wine', 'reg', 'delete', k, '/v', 'Version', '/f'], capture_output=True)
    if o.get('okno'): return ['wine', 'explorer', f'/desktop=MistOS{zlib.crc32(p.encode("utf-8", "surrogateescape")) % 10000},{o["okno"]}', 'Z:' + p.replace('/', '\\')]
    return ['wine', 'start', '/unix', p]

# ---------------------------------------------------------------- szyfrowanie
def wolna(c):
    b, e = os.path.splitext(c); n = 2; w = c
    while os.path.lexists(w): w = f'{b} ({n}){e}'; n += 1
    return w
def zaszyfruj(p, haslo, stop=lambda: False):
    """Archiwum ZIP z haslem (AES-256), ktore otworza takze 7-Zip, WinRAR i Pliki. Haslo nie trafia do wiersza polecen, gdzie widzialyby je inne programy."""
    import ctypes as C
    L = C.CDLL('libarchive.so.13'); P, S = C.c_void_p, C.c_char_p
    for n, z, *a in (('archive_write_new', P), ('archive_write_set_format_zip', C.c_int, P), ('archive_write_set_options', C.c_int, P, S), ('archive_write_set_passphrase', C.c_int, P, S), ('archive_write_open_filename', C.c_int, P, S), ('archive_write_header', C.c_int, P, P), ('archive_write_data', C.c_ssize_t, P, S, C.c_size_t), ('archive_write_close', C.c_int, P), ('archive_write_free', C.c_int, P), ('archive_error_string', S, P), ('archive_entry_new', P), ('archive_entry_free', None, P), ('archive_entry_set_pathname_utf8', None, P, S), ('archive_entry_set_size', None, P, C.c_int64), ('archive_entry_set_filetype', None, P, C.c_uint), ('archive_entry_set_perm', None, P, C.c_uint), ('archive_entry_set_mtime', None, P, C.c_long, C.c_long)): f = getattr(L, n); f.restype, f.argtypes = z, a
    a = L.archive_write_new(); t = wolna(p.rstrip('/') + '.zip.czesc'); g = os.path.dirname(p.rstrip('/'))
    def ok(k):
        if k < 0: raise OSError((L.archive_error_string(a) or b'').decode('utf-8', 'replace') or _('Nie udało się zaszyfrować'))
    def dodaj(x):
        s = os.lstat(x)
        if not (stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode)): return
        e = L.archive_entry_new(); kat = stat.S_ISDIR(s.st_mode)
        try:
            L.archive_entry_set_pathname_utf8(e, (os.path.relpath(x, g) + ('/' if kat else '')).encode('utf-8')); L.archive_entry_set_filetype(e, 0o040000 if kat else 0o100000); L.archive_entry_set_perm(e, stat.S_IMODE(s.st_mode)); L.archive_entry_set_mtime(e, int(s.st_mtime), 0); L.archive_entry_set_size(e, 0 if kat else s.st_size); ok(L.archive_write_header(a, e))
            if kat: return
            with open(x, 'rb') as f:
                while b := f.read(1 << 20):
                    if stop(): raise InterruptedError
                    ok(L.archive_write_data(a, b, len(b)))
        finally: L.archive_entry_free(e)
    try:
        ok(L.archive_write_set_format_zip(a)); ok(L.archive_write_set_options(a, b'zip:encryption=aes256')); ok(L.archive_write_set_passphrase(a, haslo.encode('utf-8'))); ok(L.archive_write_open_filename(a, os.fsencode(t))); os.chmod(t, 0o600); dodaj(p.rstrip('/'))
        if os.path.isdir(p) and not os.path.islink(p): [dodaj(os.path.join(r, x)) for r, d, f in os.walk(p) for x in d + f]
        ok(L.archive_write_close(a)); c = wolna(p.rstrip('/') + '.zip'); os.rename(t, c); return c
    finally:
        L.archive_write_free(a)
        if os.path.exists(t): os.remove(t)
