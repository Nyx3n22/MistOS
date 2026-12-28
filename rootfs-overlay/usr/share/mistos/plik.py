"""Pliki i programy: uruchamianie (zwykle, jako administrator, za pomoca wybranego programu) i okno Wlasciwosci.
Uzycie: mistos-plik uruchom|admin|zapomoca|zamien|wlasciwosci|edytuj|pusty SCIEZKA...  albo  wlasciwosci|admin app:ID.desktop  albo  wlasciwosci dysk:SCIEZKA"""
import hashlib, os, pwd, grp, shlex, stat, subprocess, sys, threading
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GioUnix, GLib, Gtk, Pango
import kod_jezyki as J
import styl
from tlumaczenia import EN, _
from wspolne import blad, kafelek, na_okno

STYL = '''
.plik .duza-nazwa { font-size: 20px; font-weight: 700; letter-spacing: -.3px; } .plik .pod { color: alpha(currentColor, .62); font-size: 13.5px; }
.plik button.olowek { min-width: 30px; min-height: 30px; padding: 0; background: var(--accent-bg-color); color: var(--accent-fg-color); } .plik menubutton.olowek > button { min-width: 30px; min-height: 30px; padding: 0; border-radius: 99px; background: var(--popover-bg-color); color: var(--window-fg-color); box-shadow: 0 1px 4px rgba(0,0,0,.35); }
.plik row.property .title { font-size: 12.5px; } .plik .boxed-list > row { min-height: 48px; }
'''
def cicho(p, **k): return subprocess.Popen(p, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **k)
def pod_haslem(*p): return cicho(['sh', '-c', 'pkexec /usr/lib/mistos/jako-admin "$@"; true', 'sh', *p])   # pkexec odmawia, gdy proces, ktory go uruchomil, juz sie skonczyl; tu czeka na niego powloka
def info(id_):
    try: return GioUnix.DesktopAppInfo.new(id_) or None
    except TypeError: return None
def desktop(p):
    """Program ze skrotu .desktop."""
    try: return GioUnix.DesktopAppInfo.new_from_filename(p) if p.endswith('.desktop') else None
    except TypeError: return None
def program_binarny(p):
    try:
        with open(p, 'rb') as f: return f.read(4) == b'\x7fELF'
    except OSError: return False
def flatpak(a): return a.get_string('X-Flatpak') if a else None

# ---------------------------------------------------------------- uruchamianie
def uruchom(p):
    a = desktop(p)
    if a: a.launch([], None); return
    if os.path.isdir(p) or not (J.uruchamialny(p) or program_binarny(p) or os.access(p, os.X_OK)): Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(os.path.abspath(p)), None); return
    import plik_zmiany as Z   # opcje z zakladki Uruchamianie albo Zgodnosc
    p = os.path.abspath(p); e = os.path.splitext(p)[1].lower(); o = Z.opcje(p)
    if e in ('.exe', '.msi'): a, k, s = Z.polecenie(p, Z.wine(p, o), o); cicho(a, cwd=k, env=s); return
    if e in ('.html', '.htm'): Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(p), None); return
    if e == '.appimage' or program_binarny(p):
        os.access(p, os.X_OK) or os.chmod(p, os.stat(p).st_mode | 0o100); a, k, s = Z.polecenie(p, [p], o); cicho(a, cwd=k, env=s); return
    a, k, s = Z.polecenie(p, ['mist', 'run', '--okno', p], o); r = [f'{n}={w}' for n, w in s.items() if os.environ.get(n) != w]; cicho(['mistos-terminal', k, '-e', *(['env', *r] if r else []), *a])
def jako_admin(p):
    """Program z oknem dostaje wlasne, oddzielne srodowisko administratora, skrypt otwiera sie w czerwonym Terminalu, folder w Plikach, a zwykly plik w edytorze."""
    a = info(p[4:]) if p.startswith('app:') else desktop(p); ekran = [os.environ.get('WAYLAND_DISPLAY', 'wayland-0'), os.environ.get('XDG_RUNTIME_DIR', ''), os.environ.get('DISPLAY', ''), os.environ.get('XAUTHORITY', '')]
    if a:
        if flatpak(a): return _('Programy z MistStore działają w izolacji i nie mogą dostać uprawnień administratora.')
        if 'org.gnome.Nautilus' in (a.get_id() or p): cicho(['nautilus', '--new-window', 'admin:///']); return None
        if 'mistos-terminal' in (a.get_id() or p): cicho(['mistos-terminal', '--admin']); return None
        pol = [x for x in shlex.split(a.get_commandline() or '') if not (x.startswith('%') and len(x) == 2)]; pod_haslem(*ekran, *pol); return None
    p = os.path.abspath(p)
    if os.path.isdir(p): cicho(['nautilus', '--new-window', 'admin://' + GLib.filename_to_uri(p)[7:]]); return None
    e = os.path.splitext(p)[1].lower()
    if e == '.deb': cicho(['mistos-ustawienia', 'plik', p]); return None
    if e == '.appimage' or program_binarny(p): os.access(p, os.X_OK) or os.chmod(p, os.stat(p).st_mode | 0o100); pod_haslem(*ekran, p); return None
    if J.uruchamialny(p) and e not in ('.html', '.htm', '.exe', '.msi') or os.access(p, os.X_OK): cicho(['mistos-terminal', '--admin', os.path.dirname(p), '-e', 'mist', 'run', '--okno', p]); return None
    cicho(['mistos-kod', 'admin://' + GLib.filename_to_uri(p)[7:]]); return None

INTERPRETERY = [('Python', 'python3', 'text/x-python'), ('Node.js', 'node', 'text/javascript'), ('Bash', 'bash', 'application/x-shellscript'), ('Java', 'java', 'text/x-java'), ('PHP', 'php', 'application/x-php'), ('Ruby', 'ruby', 'application/x-ruby'), ('Lua', 'lua', 'text/x-lua'), ('Wine (Windows)', 'wine', 'application/x-msdownload')]
class ZaPomoca(Adw.ApplicationWindow):
    """Otworz za pomoca: polecane programy, wszystkie programy i jezyki skryptow."""
    def __init__(self, app, pliki):
        super().__init__(application=app, title=_('Otwórz za pomocą')); styl.rozmiar_okna(self, 460, 640); self.add_css_class('mist'); self.add_css_class('plik'); self.pliki = [Gio.File.new_for_commandline_arg(p) for p in pliki]; f = self.pliki[0]
        try: self.typ = f.query_info('standard::content-type', 0, None).get_content_type()
        except GLib.Error: self.typ = 'application/octet-stream'
        self.szuk = Gtk.SearchEntry(placeholder_text=_('Szukaj programu'), margin_start=16, margin_end=16, margin_bottom=6); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_start=16, margin_end=16, margin_top=8, margin_bottom=16)
        v.append(Gtk.Label(label=(f.get_basename() or '') + (f'  +{len(pliki) - 1}' if len(pliki) > 1 else ''), css_classes=['pod'], ellipsize=Pango.EllipsizeMode.MIDDLE)); pol = Gio.AppInfo.get_recommended_for_type(self.typ); mam = {a.get_id() for a in pol}; self.wiersze = []
        self.grupa(v, _('Polecane'), [self.program(a) for a in pol])
        if f.get_path() and not os.path.isdir(f.get_path()): self.grupa(v, _('Uruchom w Terminalu'), [self.jezyk(*x) for x in INTERPRETERY if GLib.find_program_in_path(x[1])])
        self.grupa(v, _('Wszystkie programy'), [self.program(a) for a in sorted(Gio.AppInfo.get_all(), key=lambda a: a.get_name().casefold()) if a.should_show() and a.get_id() not in mam])
        self.zawsze = Gtk.CheckButton(label=_('Zawsze otwieraj tak ten typ plików'), margin_start=16, margin_end=16, margin_top=10, margin_bottom=14); self.szuk.connect('search-changed', self.filtruj); self.szuk.set_key_capture_widget(self)
        w = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=v, hscrollbar_policy=Gtk.PolicyType.NEVER)); w.add_top_bar(Adw.HeaderBar()); w.add_top_bar(self.szuk); w.add_bottom_bar(self.zawsze); self.set_content(w); k = Gtk.EventControllerKey(); k.connect('key-pressed', lambda _c, x, *_a: x == Gdk.KEY_Escape and (self.close() or True)); self.add_controller(k)
    def grupa(self, v, t, w):
        if not w: return
        g = Adw.PreferencesGroup(title=t); [g.add(x) for x in w]; v.append(g); self.wiersze.append((g, w))
    def program(self, a):
        r = Adw.ActionRow(title=GLib.markup_escape_text(a.get_name()), activatable=True); r.add_prefix(Gtk.Image(gicon=a.get_icon() or Gio.ThemedIcon.new('application-x-executable'), pixel_size=32, margin_top=5, margin_bottom=5)); r.connect('activated', lambda _x: self.otworz(a)); return r
    def jezyk(self, n, pol, typ): r = Adw.ActionRow(title=n, activatable=True); r.add_prefix(Gtk.Image(gicon=Gio.content_type_get_icon(typ), pixel_size=32, margin_top=5, margin_bottom=5)); r.connect('activated', lambda _x: (cicho(['mistos-terminal', os.path.dirname(self.pliki[0].get_path()), '-e', 'mist', 'run', '--okno', '--w', pol, self.pliki[0].get_path()]), self.close())); return r
    def filtruj(self, _x):
        q = self.szuk.get_text().casefold()
        for g, w in self.wiersze: [r.set_visible(q in r.get_title().casefold()) for r in w]; g.set_visible(any(r.get_visible() for r in w))
    def otworz(self, a):
        try:
            if self.zawsze.get_active(): a.set_as_default_for_type(self.typ)
            a.launch(self.pliki, self.get_display().get_app_launch_context()); self.close()
        except GLib.Error as e: blad(self, _('Nie udało się otworzyć'), e.message)

class Zamien(Adw.ApplicationWindow):
    """Zamiana na inny format: lista celow, praca w tle, wynik obok pliku."""
    def __init__(self, app, p):
        super().__init__(application=app, title=_('Zamień na…')); styl.rozmiar_okna(self, 460, 640); self.add_css_class('mist'); self.add_css_class('plik'); self.p = os.path.abspath(p); self.proc = None; self.przerwane = False
        self.stos = Gtk.Stack(); w = Adw.ToolbarView(content=self.stos); w.add_top_bar(Adw.HeaderBar()); self.set_content(w); self.connect('close-request', lambda _x: self.przerwij()); self.lista()
    def przerwij(self):
        self.przerwane = True
        if self.proc and self.proc.poll() is None:
            try: os.killpg(self.proc.pid, 15)
            except OSError: pass   # wlasnie sie skonczyl
        return False
    def strona(self, w): s = self.stos.get_visible_child(); self.stos.add_child(w); self.stos.set_visible_child(w); s and self.stos.remove(s)
    def lista(self):
        import zamiana as Z; c = Z.cele(self.p) if os.path.isfile(self.p) else []; s = Adw.PreferencesPage(); g = Adw.PreferencesGroup(); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); v.append(Gtk.Image(gicon=Gio.content_type_get_icon(Gio.content_type_guess(self.p, None)[0]), pixel_size=64)); v.append(Gtk.Label(label=os.path.basename(self.p), css_classes=['duza-nazwa'], wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, justify=Gtk.Justification.CENTER)); g.add(v); s.add(g)
        if not c: self.strona(Adw.StatusPage(icon_name='dialog-question-symbolic', title=_('Tego pliku nie da się zamienić'), description=_('Obsługiwane są pliki z kodem C, C++, Go, Rust, Java i Python, zdjęcia, muzyka, filmy i dokumenty.'))); return
        g = Adw.PreferencesGroup(title=_('Wybierz format'), description=_('Oryginalny plik zostaje bez zmian.')); s.add(g)
        for x in c:
            br = Z.brakuje(x[3]); r = Adw.ActionRow(title=GLib.markup_escape_text(x[1] + (f' ({x[0]})' if x[0] and x[0][1:].upper() not in x[1].upper() else '')), subtitle=GLib.markup_escape_text(' · '.join(o for o in (x[2], _('najpierw doinstaluje narzędzia') if br else '') if o)), activatable=True); r.add_prefix(Gtk.Image(gicon=Gio.content_type_get_icon(Gio.content_type_guess('x' + x[0], None)[0] if x[0] else 'application/x-executable'), pixel_size=36, margin_top=6, margin_bottom=6)); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _x, x=x, br=br: self.start(x, br)); g.add(r)
        self.strona(s)
    def start(self, x, br):
        import tempfile, zamiana as Z; self.przerwane = False; cel = Z.wynik(self.p, x[0]); st = Adw.StatusPage(child=Adw.Spinner(width_request=48, height_request=48), title=_('Doinstalowuję narzędzia…') if br else _('Zamieniam…'), description=os.path.basename(cel)); self.strona(st)
        def praca():
            log, ok = '', True
            with tempfile.TemporaryDirectory(prefix='mistos-') as k:
                try: pol = ([['pkexec', '/usr/lib/mistos/mist-root', 'install', *br.split()]] if br else []) + x[4](self.p, os.path.join(k, 'wynik' + x[0]), k)
                except (OSError, UnicodeError) as e: pol, log, ok = [], str(e), False
                for n, c in enumerate(pol):
                    if self.przerwane: return
                    if br and n == 1: na_okno(st.set_title, _('Zamieniam…'))
                    try: self.proc = subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', start_new_session=True, cwd=k); log = self.proc.communicate()[0]; ok = self.proc.returncode == 0
                    except OSError as e: log, ok = str(e), False
                    if not ok: break
                t = os.path.join(k, 'wynik' + x[0])
                if ok and not os.path.exists(t): ok = False
                if ok and not self.przerwane:
                    try: __import__('shutil').move(t, cel)
                    except OSError as e: ok, log = False, str(e)
            self.przerwane or na_okno(self.koniec, ok, cel, log.replace(k, '').strip()[-1500:])
        threading.Thread(target=praca, daemon=True).start()
    def koniec(self, ok, cel, log):
        b = Adw.WrapBox(child_spacing=8, line_spacing=8, align=.5)
        def dodaj(t, f, *k): g = Gtk.Button(label=t, css_classes=['pill', *k]); g.connect('clicked', lambda _x: f()); b.append(g)
        if ok:
            import profil; profil.dodaj('zamiana'); s = Adw.StatusPage(icon_name='object-select-symbolic', title=_('Gotowe'), description=GLib.markup_escape_text(f'{os.path.basename(cel)}\n{rozmiar(os.path.getsize(cel))}'), child=b); dodaj(_('Pokaż w Plikach'), lambda: Gtk.FileLauncher(file=Gio.File.new_for_path(cel)).open_containing_folder(self, None, None), 'suggested-action')
            if not cel.endswith(('.dll', '.so')): dodaj(_('Otwórz'), lambda: cicho(['mistos-plik', 'uruchom', cel]))
        else:
            t = Gtk.Label(label=log or _('Brak szczegółów'), selectable=True, wrap=True, xalign=0, css_classes=['monospace']); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); v.append(Gtk.ScrolledWindow(child=t, min_content_height=170, hscrollbar_policy=Gtk.PolicyType.NEVER)); v.append(b); s = Adw.StatusPage(icon_name='dialog-warning-symbolic', title=_('Nie udało się zamienić'), child=v)
        dodaj(_('Inny format'), self.lista); self.strona(s)

# ---------------------------------------------------------------- Wlasciwosci
def dataczas(t): return GLib.DateTime.new_from_unix_local(int(t)).format('%-d %B %Y, %H:%M') if t else '–'
def rozmiar(b): return GLib.format_size_full(b, GLib.FormatSizeFlags.LONG_FORMAT) if b >= 1000 else f'{b} B'
def waga_folderu(p, stop):
    b = n = k = 0
    for r, d, f in os.walk(p):
        if stop(): return None
        k += len(d)
        for x in f:
            try: b += os.lstat(os.path.join(r, x)).st_size; n += 1
            except OSError: pass   # plik zniknal w trakcie liczenia
    return b, n, k
def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    co, cele = sys.argv[1], sys.argv[2:]
    if co == 'uruchom': [uruchom(p) for p in cele]; return
    if co == 'pusty':   # pusty plik nie ma tresci, po ktorej system poznaje rodzaj: decyduje nazwa
        for p in cele:
            p = Gio.File.new_for_commandline_arg(p).get_path() or p; r = Gio.content_type_guess(p, None)[0]; a = Gio.AppInfo.get_default_for_type(r, False) or Gio.AppInfo.get_default_for_type('text/plain', False); a and a.launch([Gio.File.new_for_path(p)], None)
        return
    if co == 'edytuj': cicho(['mistos-kod', *cele]); return
    if co == 'admin':
        for p in cele:
            z = jako_admin(p)
            if z: cicho(['notify-send', '-a', 'MistOS', '-i', 'dialog-information', _('Uruchom jako administrator'), z])
        return
    app = Adw.Application(application_id='pl.mistos.wlasciwosci', flags=Gio.ApplicationFlags.NON_UNIQUE)
    def start(a):
        styl.zaloz(a, STYL)
        if co == 'zapomoca': ZaPomoca(a, cele).present()
        elif co == 'zamien': [Zamien(a, c).present() for c in cele[:6]]
        else:
            from wlasciwosci import Wlasciwosci
            if len(cele) > 1 and all(not c.startswith(('app:', 'dysk:')) for c in cele): Wlasciwosci(a, cele).present()   # kilka plikow: jedno wspolne okno
            else: [Wlasciwosci(a, c).present() for c in cele[:6]]
    app.connect('activate', start); sys.exit(app.run([sys.argv[0]]))
if __name__ == '__main__': main()
