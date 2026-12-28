"""Udostepnianie folderu albo pliku w sieci lokalnej: maly serwer WWW tylko do pobierania, dziala, dopoki otwarte jest okno Wlasciwosci."""
import html, http.server, ipaddress, os, secrets, shutil, socket, subprocess, threading, urllib.parse, zipfile
from gi.repository import Gio, GLib
from tlumaczenia import _

def adresy():
    """Adresy tego komputera w sieci lokalnej, najpierw ten z polaczenia z internetem."""
    w = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s: s.connect(('192.0.2.1', 9)); w.append(s.getsockname()[0])   # nic nie wysyla, tylko wybiera karte sieciowa
    except OSError: pass
    try: w += subprocess.run(['hostname', '-I'], capture_output=True, text=True).stdout.split()
    except OSError: pass
    return [x for x in dict.fromkeys(w) if ':' not in x and ipaddress.ip_address(x).is_private and not x.startswith('127.')]
def zapora():
    try: return 'ENABLED=yes' in open('/etc/ufw/ufw.conf').read()
    except OSError: return False
STRONA = '''<!doctype html><html lang="{j}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{t}</title><style>
:root{{color-scheme:light dark}}body{{font:16px/1.5 system-ui,sans-serif;max-width:760px;margin:0 auto;padding:32px 18px}}h1{{font-size:24px;margin:0 0 4px}}p{{color:#80838a;margin:0 0 20px}}
a{{color:inherit;text-decoration:none}}ul{{list-style:none;margin:0;padding:0;border:1px solid #8883;border-radius:14px;overflow:hidden}}li+li{{border-top:1px solid #8883}}li a{{display:flex;gap:14px;padding:13px 16px}}li a:hover{{background:#8882}}li span:first-of-type{{flex:1;overflow-wrap:anywhere}}small{{color:#80838a;white-space:nowrap}}
.b{{display:inline-block;background:#3b82f6;color:#fff;padding:10px 20px;border-radius:99px;margin-bottom:20px}}</style><h1>{t}</h1><p>{o}</p>{b}<ul>{l}</ul></html>'''
class Serwer:
    def __init__(self, p, licz):
        """licz(ile): ile razy cos pobrano; wolane z watku serwera."""
        self.p, self.klucz, self.licz, self.ile, self.pk = os.path.realpath(p), secrets.token_urlsafe(6), licz, 0, None; ja = self
        class H(http.server.BaseHTTPRequestHandler):
            timeout = 60
            def log_message(self, *_a): pass
            def do_HEAD(self): self.do_GET()
            def do_GET(self):
                try: ja.obsluz(self)
                except (BrokenPipeError, ConnectionResetError, TimeoutError): pass   # przerwane pobieranie
        class S(http.server.ThreadingHTTPServer): daemon_threads = True; address_family = socket.AF_INET
        for port in (*range(8765, 8785), 0):
            try: self.s = S(('0.0.0.0', port), H); break
            except OSError: continue
        self.port = self.s.server_address[1]; threading.Thread(target=self.s.serve_forever, daemon=True).start()
    def adres(self, ip): return f'http://{ip}:{self.port}/{self.klucz}/'
    def otworz_zapore(self):
        """Prosi o haslo i wpuszcza siec lokalna. Regula znika sama, gdy okno sie zamknie."""
        if not zapora(): return True
        self.pk = subprocess.Popen(['pkexec', '/usr/lib/mistos/plik-prawa', 'port', str(self.port)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); return self.pk.stdout.readline().strip() == 'gotowe'
    def koniec(self):
        threading.Thread(target=lambda: (self.s.shutdown(), self.s.server_close()), daemon=True).start()
        if self.pk and self.pk.stdin: self.pk.stdin.close()
    def obsluz(self, h):
        ip = ipaddress.ip_address(h.client_address[0])
        c = urllib.parse.unquote(urllib.parse.urlsplit(h.path).path).split('/', 2)
        if not (ip.is_private or ip.is_loopback) or len(c) < 2 or not secrets.compare_digest(c[1].encode(), self.klucz.encode()): h.send_error(404); return
        if len(c) == 2: h.send_response(301); h.send_header('Location', f'/{self.klucz}/'); h.end_headers(); return
        w = c[2]; wszystko = w == '.wszystko.zip'; x = self.p if wszystko or not w else os.path.realpath(os.path.join(self.p, w)) if os.path.isdir(self.p) else self.p if w == os.path.basename(self.p) else ''
        if not x or x != self.p and not x.startswith(self.p + os.sep) or any(k.startswith('.') for k in os.path.relpath(x, self.p).split(os.sep) if k != '.') or not os.path.exists(x): h.send_error(404); return
        if wszystko and os.path.isdir(self.p): self.zip(h); return
        if os.path.isdir(x) or not w: self.lista(h, x); return
        self.plik(h, x)
    def policz(self): self.ile += 1; self.licz(self.ile)
    def lista(self, h, x):
        jeden = not os.path.isdir(self.p); n = [os.path.basename(self.p)] if jeden else sorted((k for k in os.listdir(x) if not k.startswith('.')), key=lambda k: (not os.path.isdir(os.path.join(x, k)), k.casefold())); wz = '' if x == self.p else os.path.relpath(x, self.p); l = []
        if wz: l.append(f'<li><a href="{urllib.parse.quote("/" + self.klucz + "/" + os.path.dirname(wz))}"><span>↑ {html.escape(_("Wyżej"))}</span></a></li>')
        for k in n:
            s = self.p if jeden else os.path.join(x, k)
            try: r = '' if os.path.isdir(s) else GLib.format_size(os.path.getsize(s))
            except OSError: continue
            l.append(f'<li><a href="{urllib.parse.quote("/" + self.klucz + "/" + os.path.join(wz, k))}"><span>{"📁" if os.path.isdir(s) else "📄"} {html.escape(k)}</span><small>{r}</small></a></li>')
        b = '' if jeden else f'<a class="b" href="/{self.klucz}/.wszystko.zip">{html.escape(_("Pobierz wszystko"))}</a>'; d = STRONA.format(j=_('pl'), t=html.escape(os.path.basename(x)), o=html.escape(_('Udostępnione z komputera {}').format(socket.gethostname())), b=b, l=''.join(l)).encode('utf-8')
        h.send_response(200); h.send_header('Content-Type', 'text/html; charset=utf-8'); h.send_header('Content-Length', str(len(d))); h.send_header('Cache-Control', 'no-store'); h.end_headers(); h.command == 'HEAD' or h.wfile.write(d)
    def plik(self, h, x):
        r = os.path.getsize(x); a, b = 0, r - 1; z = h.headers.get('Range', '')
        if z.startswith('bytes=') and ',' not in z:   # wznawianie i przewijanie filmu
            try: p, _x, q = z[6:].partition('-'); a, b = (int(p), min(int(q), r - 1) if q else r - 1) if p else (max(0, r - int(q)), r - 1)
            except ValueError: a, b = 0, r - 1
            if a >= r: h.send_response(416); h.send_header('Content-Range', f'bytes */{r}'); h.end_headers(); return
        h.send_response(206 if z else 200); h.send_header('Content-Type', Gio.content_type_get_mime_type(Gio.content_type_guess(x, None)[0]) or 'application/octet-stream'); h.send_header('Content-Length', str(max(0, b - a + 1))); h.send_header('Accept-Ranges', 'bytes'); z and h.send_header('Content-Range', f'bytes {a}-{b}/{r}'); h.send_header('Content-Disposition', "attachment; filename*=UTF-8''" + urllib.parse.quote(os.path.basename(x))); h.end_headers()
        if h.command == 'HEAD': return
        a or self.policz(); zos = b - a + 1
        with open(x, 'rb') as f:
            f.seek(a)
            while zos > 0 and (k := f.read(min(1 << 18, zos))): h.wfile.write(k); zos -= len(k)
    def zip(self, h):
        h.send_response(200); h.send_header('Content-Type', 'application/zip'); h.send_header('Content-Disposition', "attachment; filename*=UTF-8''" + urllib.parse.quote(os.path.basename(self.p) + '.zip')); h.send_header('Connection', 'close'); h.end_headers()
        if h.command == 'HEAD': return
        self.policz()
        with zipfile.ZipFile(h.wfile, 'w', zipfile.ZIP_STORED) as z:   # bez sciskania: zdjecia i filmy i tak sa juz scisniete
            for r, d, f in os.walk(self.p):
                d[:] = [k for k in d if not k.startswith('.')]
                for k in f:
                    s = os.path.join(r, k)
                    if k.startswith('.') or os.path.islink(s) or not os.path.isfile(s): continue
                    try: z.write(s, os.path.relpath(s, os.path.dirname(self.p)))
                    except (PermissionError, ValueError): pass
        h.close_connection = True
def kod_qr(t):
    """Kod QR jako obraz SVG albo None, gdy nie ma programu qrencode."""
    if not shutil.which('qrencode'): return None
    r = subprocess.run(['qrencode', '-t', 'SVG', '-m', '2', '-o', '-', t], capture_output=True); return r.stdout if r.returncode == 0 else None
