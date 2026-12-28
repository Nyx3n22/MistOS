"""Zalaczniki MistAI: tresc plikow dla modelu (tekst, PDF, dokumenty, arkusze), zdjecia i klatki z filmow oraz tworzenie plikow z odpowiedzi."""
import base64, csv, hashlib, io, json, os, re, shutil, subprocess, tempfile, zipfile
from gi.repository import Gio, GLib
from tlumaczenia import _

KAT = os.path.join(GLib.get_user_data_dir(), 'mistos', 'ai', 'zalaczniki'); BOK = 896
OBRAZY = ('.png', '.jpg', '.jpeg', '.jfif', '.webp', '.bmp', '.gif', '.tif', '.tiff', '.avif', '.heic', '.heif', '.svg'); FILMY = ('.mp4', '.mkv', '.webm', '.mov', '.avi', '.wmv', '.m4v', '.mpg', '.mpeg', '.3gp')
BIURO = ('.docx', '.doc', '.odt', '.rtf', '.pptx', '.ppt', '.odp'); ARKUSZE = ('.xlsx', '.xls', '.ods')
class Blad(Exception): pass
def rodzaj(p):
    e = os.path.splitext(p)[1].lower()
    return 'obraz' if e in OBRAZY else 'film' if e in FILMY else 'tekst'
def _kopia(i):
    """Zmniejszone zdjecie zostaje przy rozmowie, zeby dalo sie do niej wrocic takze po usunieciu oryginalu."""
    from PIL import Image
    i.thumbnail((BOK, BOK), Image.Resampling.LANCZOS); b = io.BytesIO(); i.convert('RGB').save(b, 'JPEG', quality=88); os.makedirs(KAT, mode=0o700, exist_ok=True); p = os.path.join(KAT, hashlib.sha1(b.getvalue()).hexdigest()[:20] + '.jpg')
    with open(p, 'wb') as f: f.write(b.getvalue())
    return p
def _obraz(p):
    from PIL import Image, ImageOps
    if p.lower().endswith('.svg'):
        import gi; gi.require_version('GdkPixbuf', '2.0'); from gi.repository import GdkPixbuf
        x = GdkPixbuf.Pixbuf.new_from_file_at_size(p, BOK, BOK); ok, b = x.save_to_bufferv('png', [], []); i = Image.open(io.BytesIO(b)).convert('RGBA'); t = Image.new('RGBA', i.size, 'white'); t.alpha_composite(i); return _kopia(t)
    try: i = ImageOps.exif_transpose(Image.open(p)); i.load(); return _kopia(i)
    except (OSError, ValueError, SyntaxError):   # HEIC i inne, ktorych Pillow nie zna
        with tempfile.TemporaryDirectory() as k:
            c = os.path.join(k, 'x.png'); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p, '-frames:v', '1', c], capture_output=True)
            if not os.path.exists(c): raise Blad(_('Nie umiem otworzyć tego zdjęcia.'))
            return _kopia(Image.open(c))
def _film(p, ile=6):
    """Kilka klatek rozlozonych rowno: [(sekunda, plik)]."""
    from PIL import Image
    try: d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p], capture_output=True, text=True, timeout=20).stdout.strip() or 0)
    except (ValueError, subprocess.TimeoutExpired): d = 0
    if d <= 0: raise Blad(_('Nie umiem otworzyć tego filmu.'))
    w = []
    with tempfile.TemporaryDirectory() as k:
        for n in range(ile if d > 3 else 2):
            t = d * (n + .5) / (ile if d > 3 else 2); c = os.path.join(k, f'{n}.png'); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', p, '-frames:v', '1', '-vf', 'scale=512:512:force_original_aspect_ratio=decrease', c], capture_output=True, timeout=60)
            if os.path.exists(c): w.append((t, _kopia(Image.open(c))))
    if not w: raise Blad(_('Nie umiem otworzyć tego filmu.'))
    return w
def _biuro(p, na):
    with tempfile.TemporaryDirectory() as k:
        subprocess.run(['soffice', f'-env:UserInstallation=file://{k}/profil', '--headless', '--convert-to', na, '--outdir', k, p], capture_output=True, timeout=120); c = os.path.join(k, os.path.splitext(os.path.basename(p))[0] + '.' + na.split(':')[0])
        if not os.path.exists(c): raise Blad(_('Nie umiem odczytać tego dokumentu.'))
        return open(c, encoding='utf-8', errors='replace').read()
def _tresc(p):
    e = os.path.splitext(p)[1].lower()
    if e == '.pdf':
        if not shutil.which('pdftotext'): raise Blad(_('Do czytania PDF brakuje dodatku. Zainstaluje go MistUpdate.'))
        t = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', p, '-'], capture_output=True, text=True, errors='replace', timeout=60).stdout
        if len(t.strip()) < 20: raise Blad(_('W tym PDF są same obrazy, bez tekstu. Zrób zrzut strony i dodaj go jako zdjęcie.'))
        return re.sub(r'[ \t]{3,}', '  ', t)
    if e in BIURO: return _biuro(p, 'txt:Text (encoded):UTF8') if e not in ('.pptx', '.ppt', '.odp') else _slajdy(p)
    if e in ARKUSZE: return _biuro(p, 'csv:Text - txt - csv (StarCalc):44,34,76,1')
    b = open(p, 'rb').read(3_000_000)
    if b'\0' in b[:8000] and not b.startswith((b'\xff\xfe', b'\xfe\xff')): raise Blad(_('Tego rodzaju pliku MistAI nie umie przeczytać.'))
    for k in ('utf-8-sig', 'utf-16') if b.startswith((b'\xff\xfe', b'\xfe\xff')) else ('utf-8-sig', 'cp1250'):
        try: return b.decode(k)
        except UnicodeDecodeError: pass
    return b.decode('utf-8', 'replace')
def _slajdy(p):
    if p.lower().endswith('.pptx'):
        with zipfile.ZipFile(p) as z: s = sorted((n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml', n)), key=lambda n: int(re.search(r'\d+', n)[0])); return '\n\n'.join(f'[{_("Slajd")} {i}]\n' + '\n'.join(re.findall(r'<a:t>([^<]*)</a:t>', z.read(n).decode('utf-8', 'replace'))) for i, n in enumerate(s, 1))
    return re.sub(r'<[^>]+>', ' ', _biuro(p, 'html'))
def wczytaj(p, znakow=9000):
    """Zalacznik do zapisania w rozmowie: {nazwa, rodzaj, tekst} albo {nazwa, rodzaj, obrazy, czasy}."""
    n, r = os.path.basename(p), rodzaj(p)
    if not os.path.isfile(p): raise Blad(_('Nie ma takiego pliku.'))
    if r == 'obraz': return {'nazwa': n, 'rodzaj': r, 'obrazy': [_obraz(p)]}
    if r == 'film': k = _film(p); return {'nazwa': n, 'rodzaj': r, 'obrazy': [x[1] for x in k], 'czasy': [round(x[0]) for x in k]}
    t = _tresc(p).lstrip('\ufeff').strip(); c = len(t)
    if c > znakow: g = int(znakow * .72); t = t[:g] + '\n\n[…]\n\n' + t[-(znakow - g):]
    return {'nazwa': n, 'rodzaj': r, 'tekst': t, 'calosc': c, 'skrocony': c > znakow}
def dla_modelu(m, wzrok):
    """Wiadomosc z rozmowy w postaci, ktora rozumie serwer modelu."""
    if m.get('obrazy'): return {'role': m['role'], 'content': f'[{_("Narysowany obraz")}: {m.get("opis") or ""}]'}
    z = m.get('zal') or []; t = m['content'] + (('\n\n' + m['dopisek']) if m.get('dopisek') else '')
    if not z: return {'role': m['role'], 'content': t}
    p = ''.join(f'[{_("Plik")}: {x["nazwa"]}' + (f', {_("fragment")}' if x.get('skrocony') else '') + f']\n```\n{x["tekst"]}\n```\n\n' for x in z if x.get('tekst')); ob = [x for x in z if x.get('obrazy')]
    if ob and not wzrok: return {'role': m['role'], 'content': p + ''.join(f'[{_("Zdjęcie")}: {x["nazwa"]}]\n' for x in ob) + t}
    if not ob: return {'role': m['role'], 'content': p + t}
    w = []
    for x in ob:
        if x['rodzaj'] == 'film': w.append({'type': 'text', 'text': _('Kolejne klatki filmu {}, w sekundach: {}').format(x['nazwa'], ', '.join(map(str, x.get('czasy', []))))})
        for o in x['obrazy']:
            if os.path.exists(o): w.append({'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + base64.b64encode(open(o, 'rb').read()).decode()}})
    return {'role': m['role'], 'content': w + [{'type': 'text', 'text': p + t}]}

# ---------------------------------------------------------------- pliki z odpowiedzi
PLIK = re.compile(r'(?:^|\n)```[ \t]*file:[ \t]*([^\n`]{1,90})\n(.*?)(?:\n```|\Z)', re.S)
KONCOWKI = {'python': 'py', 'py': 'py', 'javascript': 'js', 'js': 'js', 'typescript': 'ts', 'html': 'html', 'css': 'css', 'json': 'json', 'bash': 'sh', 'sh': 'sh', 'shell': 'sh', 'csv': 'csv', 'markdown': 'md', 'md': 'md', 'sql': 'sql', 'java': 'java', 'c': 'c', 'cpp': 'cpp', 'c++': 'cpp', 'c#': 'cs', 'csharp': 'cs', 'php': 'php', 'xml': 'xml', 'svg': 'svg', 'yaml': 'yml', 'lua': 'lua', 'go': 'go', 'rust': 'rs', 'kotlin': 'kt', 'ruby': 'rb', 'bat': 'bat', 'powershell': 'ps1', 'ini': 'ini'}
CHCE_PLIK = re.compile(r'\b(plik|dokument|pdf|docx|word|excel|xlsx|csv|arkusz|tabel|notatk|skrypt|stron[ęe] www|html|svg|rysunek|logo|file|document|spreadsheet|table|script)\w*', re.I)
TWORZ = re.compile(r'\b(stw[óo]rz|utw[óo]rz|zr[óo]b|zapisz|przygotuj|wygeneruj|napisz|create|make|generate|write|save|prepare)\b', re.I)
DOPISEK = 'Put the result in a file: a code block that starts with ```file:NAME.ext and holds the complete content.'
def chce_plik(t): return bool(TWORZ.search(t) and CHCE_PLIK.search(t))
def bezpieczna(n): n = re.sub(r'[/\\\0<>:"|?*]', '-', os.path.basename(n.strip().strip('"\'')))[:90].lstrip('.'); return n if '.' in n else (n or 'plik') + '.txt'
def _html(md):
    """Prosty Markdown na HTML dla LibreOffice."""
    import html as H
    w, lista, tab = [], None, []
    def tekst(x): x = H.escape(x); x = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', x); x = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<i>\1</i>', x); return re.sub(r'`([^`]+)`', r'<code>\1</code>', x)
    def zamknij():
        nonlocal lista, tab
        if lista: w.append(f'</{lista}>'); lista = None
        if tab: w.append('<table border="1" cellpadding="5" cellspacing="0" width="100%">' + ''.join('<tr>' + ''.join(f'<{"th" if i == 0 else "td"}>{tekst(c.strip())}</{"th" if i == 0 else "td"}>' for c in r) + '</tr>' for i, r in enumerate(tab)) + '</table>'); tab = []
    for l in md.splitlines():
        s = l.strip()
        if s.startswith('|') and s.endswith('|'):
            if not re.fullmatch(r'[|\s:-]+', s):
                if lista: zamknij()
                tab.append(s.strip('|').split('|'))
            continue
        m = re.match(r'(#{1,4})\s+(.+)', s); p = re.match(r'(?:[-*•]\s+|(\d+)[.)]\s+)(.+)', s)
        if p:
            k = 'ol' if p[1] else 'ul'
            if tab or lista and lista != k: zamknij()
            if not lista: w.append(f'<{k}>'); lista = k
            w.append(f'<li>{tekst(p[2])}</li>'); continue
        zamknij()
        if m: w.append(f'<h{len(m[1])}>{tekst(m[2])}</h{len(m[1])}>')
        elif s: w.append(f'<p>{tekst(s)}</p>')
    zamknij(); return '<html><head><meta charset="utf-8"><style>body{font-family:"Liberation Sans",sans-serif;font-size:11pt;line-height:140%} h1{font-size:20pt} h2{font-size:15pt} h3{font-size:12.5pt}</style></head><body>' + '\n'.join(w) + '</body></html>'
def zapisz(tresc, cel):
    """Zapisuje tresc w formacie wynikajacym z koncowki nazwy."""
    e = os.path.splitext(cel)[1].lower()
    if e in ('.docx', '.odt', '.pdf', '.rtf', '.doc') or e in ('.xlsx', '.ods', '.xls'):
        ark = e in ('.xlsx', '.ods', '.xls')
        with tempfile.TemporaryDirectory() as k:
            z = os.path.join(k, 'tresc.csv' if ark else 'tresc.html')
            with open(z, 'w', encoding='utf-8') as f: f.write(_csv(tresc) if ark else tresc if tresc.lstrip().lower().startswith(('<!doctype', '<html')) else _html(tresc))
            subprocess.run(['soffice', f'-env:UserInstallation=file://{k}/profil', '--headless'] + (['--infilter=CSV:44,34,76,1'] if ark else ['--infilter=HTML (StarWriter)']) + ['--convert-to', {'.docx': 'docx:MS Word 2007 XML', '.pdf': 'pdf:writer_pdf_Export', '.xlsx': 'xlsx:Calc MS Excel 2007 XML'}.get(e, e[1:]), '--outdir', k, z], capture_output=True, timeout=120); w = os.path.join(k, 'tresc' + e)
            if not os.path.exists(w): raise Blad(_('Nie udało się zapisać w tym formacie.'))
            shutil.copyfile(w, cel); return
    if e in ('.png', '.jpg', '.jpeg') and '<svg' in tresc:
        import gi; gi.require_version('GdkPixbuf', '2.0'); from gi.repository import GdkPixbuf
        with tempfile.NamedTemporaryFile('w', suffix='.svg', encoding='utf-8') as f: f.write(svg(tresc)); f.flush(); x = GdkPixbuf.Pixbuf.new_from_file_at_size(f.name, 1024, 1024); x.savev(cel, 'png' if e == '.png' else 'jpeg', [], []); return
    with open(cel, 'w', encoding='utf-8') as f: f.write((svg(tresc) if e == '.svg' else tresc).rstrip() + '\n')
def svg(t): m = re.search(r'<svg.*?</svg>', t, re.S); t = m[0] if m else t; return t if 'xmlns=' in t else t.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"', 1)
def _csv(t):
    """Model podaje przecinki, srednik albo tabele Markdown; arkusz dostaje zwykly CSV."""
    l = [x for x in t.strip().splitlines() if x.strip()]
    if l and l[0].strip().startswith('|'): r = [[c.strip() for c in x.strip().strip('|').split('|')] for x in l if not re.fullmatch(r'[|\s:-]+', x.strip())]
    else: r = list(csv.reader(l, delimiter=';' if l and l[0].count(';') > l[0].count(',') else '\t' if l and '\t' in l[0] else ','))
    b = io.StringIO(); csv.writer(b).writerows(r); return b.getvalue()
def wolna(kat, n):
    b, e = os.path.splitext(n); c = os.path.join(kat, n); i = 2
    while os.path.exists(c): c = os.path.join(kat, f'{b} ({i}){e}'); i += 1
    return c
