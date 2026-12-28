"""Okno wyboru plikow MistOS: duze miniatury, podglad, wszystkie zdjecia w jednym miejscu, ostatnie pliki i foldery.
Programy MistOS uzywaja klasy Dialog (te same metody co Gtk.FileDialog), a pozostale trafiaja tu przez portal systemowy (wybor_portal.py)."""
import hashlib, json, os, re, subprocess, threading, time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango
from tlumaczenia import _

PAMIEC = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'miniatury'); STAN = os.path.join(GLib.get_user_state_dir(), 'mistos', 'wybor.json')
ATR = 'standard::*,time::modified,metadata::custom-icon,metadata::custom-icon-name,access::can-read'
BEZ3D = os.environ.get('GSK_RENDERER') == 'cairo'
CSS = '''
.mist-wybor .boczny { background: alpha(currentColor, .035); } .mist-wybor .boczny row { border-radius: 10px; padding: 0 10px; min-height: 36px; margin: 1px 8px; } .mist-wybor .boczny row label { font-weight: 500; } .mist-wybor .boczny .dzial { font-size: 13px; font-weight: 700; opacity: .55; margin: 12px 18px 4px; }
.mist-wybor gridview { background: none; padding: 6px 10px 14px; } .mist-wybor gridview > child { padding: 8px 6px; border-radius: 14px; } .mist-wybor gridview > child:hover, .mist-wybor listview > row:hover { background: alpha(currentColor, .055); }
.mist-wybor gridview > child:selected, .mist-wybor listview > row:selected { background: alpha(var(--accent-bg-color), .16); box-shadow: inset 0 0 0 2px var(--accent-bg-color); color: inherit; } .mist-wybor listview { background: none; padding: 0 10px 12px; } .mist-wybor listview > row { border-radius: 10px; padding: 4px 10px; min-height: 36px; }
.mist-wybor .miniatura { border-radius: 9px; } .mist-wybor .nazwa { font-size: 13px; } .mist-wybor .film { background: rgba(0,0,0,.55); color: #fff; border-radius: 99px; padding: 6px; } .mist-wybor .sciezka button { padding: 3px 8px; min-height: 28px; font-weight: 500; border-radius: 8px; } .mist-wybor .sciezka button.teraz { font-weight: 700; } .mist-wybor .sciezka .miedzy { opacity: .4; }
.mist-wybor .dol { padding: 10px 14px; border-top: 1px solid alpha(currentColor, .09); } .mist-wybor .bok-podglad { padding: 16px; border-left: 1px solid alpha(currentColor, .09); } .mist-wybor .bok-podglad .tytul { font-weight: 700; } .mist-wybor .drobne { font-size: 13px; opacity: .65; } .mist-wybor .kolumny { padding: 2px 20px 6px; } .mist-wybor .kolumny button { padding: 2px 6px; min-height: 24px; font-size: 13px; font-weight: 600; opacity: .7; }
'''
_css = [False]
def zapisz_stan(**z):
    try: s = json.load(open(STAN, encoding='utf-8'))
    except (OSError, ValueError): s = {}
    s.update(z)
    try: os.makedirs(os.path.dirname(STAN), exist_ok=True); json.dump(s, open(STAN, 'w', encoding='utf-8'))
    except OSError: pass
def stan():
    try: s = json.load(open(STAN, encoding='utf-8')); return s if isinstance(s, dict) else {}
    except (OSError, ValueError): return {}
def data(t):
    if not t: return ''
    d, n = GLib.DateTime.new_from_unix_local(int(t)), GLib.DateTime.new_now_local(); r = (n.get_year() - d.get_year(), n.get_day_of_year() - d.get_day_of_year())
    return _('Dzisiaj') + d.format(', %H:%M') if r == (0, 0) else _('Wczoraj') + d.format(', %H:%M') if r == (0, 1) else d.format('%-d %b, %H:%M') if r[0] == 0 else d.format('%-d %b %Y')

def pasuje(f, i):
    """Czy plik przechodzi przez filtr. GTK nie rozumie zapisu */*, ktorym czesc programow prosi o wszystkie pliki."""
    if not hasattr(f, 'wszystko'):
        try: f.wszystko = any(t in ('*/*', '*', '*.*') for _n, t in f.to_gvariant().unpack()[1])
        except (TypeError, IndexError): f.wszystko = False
    return f.wszystko or f.match(i)

class Plik(GObject.Object):
    def __init__(self, f, i):
        super().__init__(); self.f = f; self.i = i; self.nazwa = i.get_display_name() or f.get_basename() or ''; self.typ = i.get_content_type() or ''; self.kat = i.get_file_type() == Gio.FileType.DIRECTORY; self.roz = i.get_size() if i.has_attribute('standard::size') else 0; self.czas = i.get_attribute_uint64('time::modified'); self.klucz = GLib.utf8_collate_key_for_filename(self.nazwa.casefold(), -1)
        if self.typ == 'application/x-zerosize': self.typ = Gio.content_type_guess(self.nazwa, None)[0]
    def ikona(self):
        w, n = self.i.get_attribute_as_string('metadata::custom-icon'), self.i.get_attribute_as_string('metadata::custom-icon-name')
        return Gio.FileIcon.new(Gio.File.new_for_uri(w)) if w else Gio.ThemedIcon.new(n) if n else self.i.get_icon() if self.kat else Gio.content_type_get_icon(self.typ)
    def ma_miniature(self): return not self.kat and bool(self.f.get_path()) and (self.typ.startswith(('image/', 'video/')) or self.typ == 'application/pdf')

# ---------------------------------------------------------------- miniatury
class Miniatury:
    """Robione po kolei w tle z niskim priorytetem i odkladane na dysk, wiec folder ze zdjeciami za drugim razem jest od razu."""
    def __init__(self): self.pam = OrderedDict(); self.czeka = {}; self.praca = ThreadPoolExecutor(2, initializer=lambda: self.lagodnie())
    @staticmethod
    def lagodnie():
        try: os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 12)
        except OSError: pass
    def daj(self, p, gotowe, bok=256):
        """gotowe(tekstura albo None) w watku okna; gdy jest w pamieci, od razu."""
        k = (p.f.get_path(), p.czas, bok)
        if k in self.pam: self.pam.move_to_end(k); gotowe(self.pam[k]); return
        if k in self.czeka: self.czeka[k].append(gotowe); return
        self.czeka[k] = [gotowe]
        def zrob():
            try: w = self.wczytaj(k[0], p.typ, k[1], bok)
            except Exception: w = None   # uszkodzony obraz: zostaje zwykla ikona
            def oddaj():
                self.pam[k] = Gdk.MemoryTexture.new(w[1], w[2], Gdk.MemoryFormat.R8G8B8A8, GLib.Bytes.new(w[0]), w[1] * 4) if w else None
                while len(self.pam) > 500: self.pam.popitem(last=False)
                [g(self.pam[k]) for g in self.czeka.pop(k, [])]; return False
            GLib.idle_add(oddaj)
        self.praca.submit(zrob)
    def wczytaj(self, s, typ, czas, bok):
        from PIL import Image, ImageOps
        z = os.path.join(PAMIEC, hashlib.sha1(f'{s}|{czas}|{bok}'.encode('utf-8', 'surrogateescape')).hexdigest() + '.webp')
        if os.path.exists(z):
            with Image.open(z) as o: o = o.convert('RGBA'); return o.tobytes(), *o.size
        if typ.startswith('video/'): r = subprocess.run(['ffmpeg', '-v', 'error', '-threads', '1', '-ss', '1', '-i', 'file:' + s, '-frames:v', '1', '-vf', f'scale={bok}:-2', '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True, stdin=subprocess.DEVNULL, timeout=20).stdout or subprocess.run(['ffmpeg', '-v', 'error', '-threads', '1', '-i', 'file:' + s, '-frames:v', '1', '-vf', f'scale={bok}:-2', '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True, stdin=subprocess.DEVNULL, timeout=20).stdout
        elif typ == 'application/pdf': r = subprocess.run(['pdftoppm', '-f', '1', '-l', '1', '-scale-to', str(bok), '-png', s], capture_output=True, timeout=20).stdout
        else: r = None
        try:
            import io
            o = Image.open(io.BytesIO(r) if r is not None else s); o.draft('RGB', (bok * 2, bok * 2)); o = ImageOps.exif_transpose(o); o.thumbnail((bok, bok)); o = o.convert('RGBA')
        except (OSError, ValueError, SyntaxError):
            if r is not None: return None
            b = GdkPixbuf.Pixbuf.new_from_file_at_scale(s, bok, bok, True).apply_embedded_orientation(); b = b if b.get_has_alpha() else b.add_alpha(False, 0, 0, 0); o = Image.frombytes('RGBA', (b.get_width(), b.get_height()), b.read_pixel_bytes().get_data(), 'raw', 'RGBA', b.get_rowstride())   # svg, heic, avif
        try:
            os.makedirs(PAMIEC, exist_ok=True); t = f'{z}.{threading.get_native_id()}'; o.save(t, 'WEBP', quality=82, method=2); os.replace(t, z)
        except OSError: pass
        return o.tobytes(), *o.size
MIN = None

class Okno(Adw.Window):
    """tryb: 'plik', 'pliki', 'folder', 'foldery' albo 'zapis'. koniec(lista Gio.File albo None)."""
    def __init__(self, tryb, tytul, koniec, rodzic=None, filtry=(), filtr=None, folder=None, nazwa='', przycisk=None, wybory=()):
        global MIN; MIN = MIN or Miniatury(); super().__init__(title=tytul or {'zapis': _('Zapisz jako'), 'folder': _('Wybierz folder'), 'foldery': _('Wybierz foldery'), 'pliki': _('Wybierz pliki')}.get(tryb, _('Wybierz plik')), modal=bool(rodzic), transient_for=rodzic if isinstance(rodzic, Gtk.Window) else None, width_request=420, height_request=340); self.add_css_class('mist'); self.add_css_class('mist-wybor')
        if not _css[0]: _css[0] = True; c = Gtk.CssProvider(); c.load_from_string(CSS); Gtk.StyleContext.add_provider_for_display(self.get_display(), c, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 3)
        self.tryb, self.koniec, self.oddane = tryb, koniec, False; self.wiele = tryb in ('pliki', 'foldery'); self.kat_tryb = tryb in ('folder', 'foldery'); s = stan(); self.widok = s.get('widok', 'siatka'); self.sort = s.get('sort', 'nazwa'); self.malej = bool(s.get('malej')); self.ukryte = False; self.nr = 0; self.hist, self.przod = [], []; self.gdzie = None; self.wszystko = []
        self.filtry = [f for f in filtry]; filtr and filtr not in self.filtry and self.filtry.insert(0, filtr); self.filtr = filtr or (self.filtry[0] if self.filtry else None); self.obrazy = self.tylko_obrazy()
        self.rodz = 'zapis' if tryb == 'zapis' else 'folder' if self.kat_tryb else 'obrazy' if self.obrazy else 'pliki'; import styl; styl.rozmiar_okna(self, 1010 if not self.kat_tryb else 860, 660)
        # gora
        h = Adw.HeaderBar(show_title=False); P = lambda i, t, f, **k: (lambda b: (b.connect('clicked', lambda _b: f()), b)[1])(Gtk.Button(icon_name=i, tooltip_text=t, css_classes=['flat'], **k)); self.b_bok = Gtk.ToggleButton(icon_name='sidebar-show-symbolic', tooltip_text=_('Miejsca'), css_classes=['flat'], visible=False); self.b_wst, self.b_dal = P('go-previous-symbolic', _('Wstecz'), self.wstecz), P('go-next-symbolic', _('Dalej'), self.dalej); [h.pack_start(x) for x in (self.b_bok, self.b_wst, self.b_dal, P('go-up-symbolic', _('Folder wyżej'), self.wyzej))]
        self.okr = Gtk.Box(spacing=0, css_classes=['sciezka']); self.okr_s = Gtk.ScrolledWindow(child=self.okr, vscrollbar_policy=Gtk.PolicyType.NEVER, hscrollbar_policy=Gtk.PolicyType.EXTERNAL, hexpand=True, valign=Gtk.Align.CENTER, propagate_natural_width=True); self.szuk = Gtk.SearchEntry(placeholder_text=_('Szukaj tutaj albo wpisz ścieżkę'), hexpand=True); self.szuk.set_search_delay(220); self.gora = Gtk.Stack(hexpand=True, transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=0 if BEZ3D else 120); self.gora.add_named(self.okr_s, 'sciezka'); self.gora.add_named(self.szuk, 'szukaj'); h.set_title_widget(self.gora); h.set_show_title(True)
        self.b_szu = Gtk.ToggleButton(icon_name='system-search-symbolic', tooltip_text=_('Szukaj'), css_classes=['flat']); self.b_szu.connect('toggled', lambda b: self.szukanie(b.get_active())); self.szuk.connect('search-changed', lambda _e: self.odswiez_szukanie()); self.szuk.connect('activate', lambda _e: self.enter_szukaj()); self.szuk.connect('stop-search', lambda _e: self.b_szu.set_active(False))
        self.b_wid = P('view-list-symbolic', _('Zmień widok'), self.zmien_widok); m = Gio.Menu(); a = Gio.Menu(); [a.append(n, f'wybor.sort::{k}') for k, n in (('nazwa', _('Nazwa')), ('czas', _('Data zmiany')), ('rozmiar', _('Rozmiar')), ('typ', _('Rodzaj')))]; m.append_section(_('Układaj według'), a); b = Gio.Menu(); b.append(_('Od końca'), 'wybor.malej'); b.append(_('Pokaż ukryte'), 'wybor.ukryte'); m.append_section(None, b); mb = Gtk.MenuButton(icon_name='view-more-symbolic', tooltip_text=_('Widok'), css_classes=['flat'], menu_model=m)
        self.b_now = P('folder-new-symbolic', _('Nowy folder'), self.nowy_folder); [h.pack_end(x) for x in (mb, self.b_wid, self.b_now, self.b_szu)]; g = Gio.SimpleActionGroup(); x = Gio.SimpleAction.new_stateful('sort', GLib.VariantType('s'), GLib.Variant('s', self.sort)); x.connect('activate', lambda a, v: (a.set_state(v), self.uklad(sort=v.unpack()))); g.add_action(x)
        for n in ('malej', 'ukryte'): x = Gio.SimpleAction.new_stateful(n, None, GLib.Variant('b', getattr(self, n))); x.connect('activate', lambda a, _v, n=n: (a.set_state(GLib.Variant('b', not a.get_state().unpack())), self.uklad(**{n: a.get_state().unpack()}))); g.add_action(x)
        self.insert_action_group('wybor', g); self.a_sort = g.lookup_action('sort')
        # srodek
        self.sklad = Gio.ListStore(item_type=Plik); self.wyb = Gtk.MultiSelection(model=self.sklad) if self.wiele else Gtk.SingleSelection(model=self.sklad, autoselect=False, can_unselect=True); self.wyb.connect('selection-changed', lambda *_x: self.zaznaczono())
        self.siatka = Gtk.GridView(model=self.wyb, factory=self.kafle(), min_columns=2, max_columns=9, enable_rubberband=self.wiele); self.lista = Gtk.ListView(model=self.wyb, factory=self.wiersze(), enable_rubberband=self.wiele); [w.connect('activate', lambda _w, n: self.aktywuj(self.sklad.get_item(n))) for w in (self.siatka, self.lista)]
        self.naglowki = Gtk.Box(css_classes=['kolumny']); self.nagl = {}
        for k, n, sz in (('nazwa', _('Nazwa'), 0), ('czas', _('Data zmiany'), 150), ('rozmiar', _('Rozmiar'), 90)): b = Gtk.Button(css_classes=['flat'], hexpand=not sz, halign=Gtk.Align.START if not sz else Gtk.Align.FILL, width_request=sz or -1); b.set_child(Gtk.Label(label=n, xalign=0 if k != 'rozmiar' else 1)); b.connect('clicked', lambda _b, k=k: (self.a_sort.set_state(GLib.Variant('s', k)), self.uklad(sort=k, malej=not self.malej if self.sort == k else k != 'nazwa'))); self.naglowki.append(b)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(self.naglowki); v.append(Gtk.ScrolledWindow(child=self.lista, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); self.stos = Gtk.Stack(hexpand=True, vexpand=True); self.stos.add_named(Gtk.ScrolledWindow(child=self.siatka, hscrollbar_policy=Gtk.PolicyType.NEVER), 'siatka'); self.stos.add_named(v, 'lista'); self.pusto = Adw.StatusPage(icon_name='folder-open-symbolic', css_classes=['compact']); self.stos.add_named(self.pusto, 'pusto'); self.stos.add_named(Adw.Spinner(width_request=36, height_request=36, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER), 'praca')
        # podglad
        self.pod = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=['bok-podglad'], width_request=236, hexpand=False, visible=False); self.p_obr = Gtk.Picture(height_request=170, width_request=200, content_fit=Gtk.ContentFit.CONTAIN, css_classes=['miniatura'], overflow=Gtk.Overflow.HIDDEN); self.p_iko = Gtk.Image(pixel_size=96, height_request=170); self.p_naz = Gtk.Label(wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, justify=Gtk.Justification.CENTER, css_classes=['tytul'], max_width_chars=22, lines=3, ellipsize=Pango.EllipsizeMode.MIDDLE); self.p_op = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, css_classes=['drobne'], max_width_chars=26); self.p_ram = Adw.Clamp(child=self.p_obr, maximum_size=204, tightening_threshold=204); [self.pod.append(x) for x in (self.p_ram, self.p_iko, self.p_naz, self.p_op)]
        # dol
        dol = Gtk.Box(spacing=10, css_classes=['dol']); self.nazwa = Gtk.Entry(text=nazwa or '', hexpand=True, placeholder_text=_('Nazwa pliku'), visible=tryb == 'zapis'); self.nazwa.connect('changed', lambda _e: self.przycisk_stan()); self.nazwa.connect('activate', lambda _e: self.zatwierdz()); dol.append(self.nazwa)
        self.fd = Gtk.DropDown.new_from_strings([f.get_name() or _('Pliki') for f in self.filtry]) if len(self.filtry) > 1 else None
        if self.fd: self.fd.set_selected(self.filtry.index(self.filtr)); self.fd.connect('notify::selected', lambda *_x: (setattr(self, 'filtr', self.filtry[self.fd.get_selected()]), self.pokaz())); dol.append(self.fd)
        self.wybory = []
        for ident, nap, op, dom in wybory:   # dodatkowe opcje, o ktore prosi program
            w = Gtk.DropDown.new_from_strings([n for _i, n in op]) if op else Gtk.CheckButton(label=nap, active=dom == 'true'); op and dom in [i for i, _n in op] and w.set_selected([i for i, _n in op].index(dom)); op and dol.append(Gtk.Label(label=nap)); dol.append(w); self.wybory.append((ident, w, [i for i, _n in op]))
        self.opis = Gtk.Label(xalign=0, hexpand=tryb != 'zapis', ellipsize=Pango.EllipsizeMode.END, css_classes=['drobne']); dol.append(self.opis); an = Gtk.Button(label=_('Anuluj')); an.connect('clicked', lambda _b: self.close()); self.ok = Gtk.Button(label=(przycisk or '').replace('_', '') or (_('Zapisz') if tryb == 'zapis' else _('Wybierz') if self.kat_tryb else _('Otwórz')), css_classes=['suggested-action']); self.ok.connect('clicked', lambda _b: self.zatwierdz()); dol.append(an); dol.append(self.ok)
        sr = Gtk.Box(); sr.append(self.stos); sr.append(self.pod); w = Adw.ToolbarView(content=sr); w.add_top_bar(h); w.add_bottom_bar(dol); self.podz = Adw.OverlaySplitView(content=w, sidebar=self.boczny(), min_sidebar_width=186, max_sidebar_width=210, sidebar_width_fraction=.2); self.set_content(self.podz); self.b_bok.bind_property('active', self.podz, 'show-sidebar', GObject.BindingFlags.BIDIRECTIONAL)
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 700px')); bp.add_setter(self.podz, 'collapsed', True); bp.add_setter(self.b_bok, 'visible', True); self.add_breakpoint(bp); k = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); k.connect('key-pressed', self.klawisz); self.add_controller(k); self.connect('close-request', lambda _w: self.oddaj(None) and False)
        d = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY); d.connect('drop', lambda _d, f, _x, _y: (self.idz_do_pliku(f.get_files()[0]), True)[1]); self.add_controller(d); self.b_wid.set_icon_name('view-list-symbolic' if self.widok == 'siatka' else 'view-grid-symbolic')
        b = folder or (Gio.File.new_for_uri(s['folder_' + self.rodz]) if s.get('folder_' + self.rodz) else None); self.idz(b if b and b.query_file_type(0, None) == Gio.FileType.DIRECTORY else 'zdjecia' if self.obrazy else Gio.File.new_for_path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS if tryb == 'zapis' else GLib.UserDirectory.DIRECTORY_DOWNLOAD) or GLib.get_home_dir()) if not self.kat_tryb else Gio.File.new_for_path(GLib.get_home_dir()))
        if tryb == 'zapis': k_ = self.nazwa.get_text().rfind('.'); GLib.idle_add(lambda: (self.nazwa.grab_focus(), self.nazwa.select_region(0, k_ if k_ > 0 else -1)) and False)
        self.przycisk_stan()
    # ---------------------------------------------------------------- miejsca
    def tylko_obrazy(self):
        if not self.filtr or self.tryb not in ('plik', 'pliki'): return False
        def t(typ, n): i = Gio.FileInfo(); i.set_content_type(typ); i.set_display_name(n); i.set_name(n); return pasuje(self.filtr, i)
        return t('image/jpeg', 'a.jpg') and not t('text/plain', 'a.txt') and not t('application/pdf', 'a.pdf')
    def boczny(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['boczny'], vexpand=True); t = Gtk.Label(label=self.get_title(), xalign=0, css_classes=['heading'], margin_start=18, margin_top=14, margin_bottom=10, ellipsize=Pango.EllipsizeMode.END); v.append(Gtk.WindowHandle(child=t)); self.miejsca = []; K = GLib.UserDirectory; sp = lambda k: GLib.get_user_special_dir(k); dom = GLib.get_home_dir()
        def dzial(tyt, poz):
            poz = [(n, i, c) for n, i, c in poz if c]
            if not poz: return
            tyt and v.append(Gtk.Label(label=tyt, xalign=0, css_classes=['dzial'])); l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, css_classes=['navigation-sidebar']); l.set_name('miejsca')
            for n, i, c in poz: b = Gtk.Box(spacing=11); b.append(Gtk.Image(icon_name=i, pixel_size=16)); b.append(Gtk.Label(label=n, xalign=0, ellipsize=Pango.EllipsizeMode.END)); r = Gtk.ListBoxRow(child=b); r.cel = c; l.append(r); self.miejsca.append(r)
            l.connect('row-activated', lambda _l, r: self.idz(r.cel)); v.append(l)
        pl = lambda s: Gio.File.new_for_path(s) if s and os.path.isdir(s) else None; pierw = [(_('Wszystkie zdjęcia'), 'mistos-foto-symbolic' if Gtk.IconTheme.get_for_display(self.get_display()).has_icon('mistos-foto-symbolic') else 'image-x-generic-symbolic', 'zdjecia')] if not self.kat_tryb and self.tryb != 'zapis' else []
        dzial('', ([(_('Ostatnie'), 'document-open-recent-symbolic', 'ostatnie')] if self.tryb not in ('zapis',) and not self.kat_tryb else []) + pierw + [(_('Folder domowy'), 'user-home-symbolic', pl(dom))]); dzial(_('Foldery'), [(os.path.basename(s), i, pl(s)) for s, i in ((sp(K.DIRECTORY_DESKTOP), 'user-desktop-symbolic'), (sp(K.DIRECTORY_DOWNLOAD), 'folder-download-symbolic'), (sp(K.DIRECTORY_DOCUMENTS), 'folder-documents-symbolic'), (sp(K.DIRECTORY_PICTURES), 'folder-pictures-symbolic'), (sp(K.DIRECTORY_VIDEOS), 'folder-videos-symbolic'), (sp(K.DIRECTORY_MUSIC), 'folder-music-symbolic')) if s and os.path.realpath(s) != os.path.realpath(dom)] + [('Skyfold', 'mistos-skyfold-symbolic', pl(os.path.join(dom, 'Skyfold')))])
        zak = []
        try:
            for l in open(os.path.join(GLib.get_user_config_dir(), 'gtk-3.0', 'bookmarks'), encoding='utf-8'):
                u, _s, n = l.strip().partition(' '); f = Gio.File.new_for_uri(u); u and not any(isinstance(r.cel, Gio.File) and r.cel.equal(f) for r in self.miejsca) and zak.append((n or f.get_basename() or u, 'folder-symbolic', f))
        except OSError: pass
        dzial(_('Zakładki'), zak[:12]); dy = [(x.get_name(), 'drive-removable-media-symbolic' if x.can_eject() else 'drive-harddisk-symbolic', x.get_root()) for x in Gio.VolumeMonitor.get().get_mounts() if not x.is_shadowed()]; dzial(_('Dyski'), dy + [(_('Dysk systemowy'), 'drive-harddisk-symbolic', Gio.File.new_for_path('/'))]); return Gtk.ScrolledWindow(child=v, hscrollbar_policy=Gtk.PolicyType.NEVER)
    def idz(self, cel, z_historii=False, zaznacz=None):
        if self.b_szu.get_active(): self.b_szu.set_active(False)
        if not z_historii and self.gdzie is not None and not self.to_samo(cel, self.gdzie): self.hist.append(self.gdzie); self.przod.clear()
        self.gdzie = cel; self.b_wst.set_sensitive(bool(self.hist)); self.b_dal.set_sensitive(bool(self.przod)); self.b_now.set_visible(isinstance(cel, Gio.File) and (self.tryb == 'zapis' or self.kat_tryb)); self.okruszki(); self.podz.get_collapsed() and self.podz.set_show_sidebar(False)
        for r in self.miejsca: l = r.get_parent(); l and (l.select_row(r) if self.to_samo(r.cel, cel) else l.get_selected_row() is r and l.unselect_row(r))
        self.czytaj(lambda: self.zbierz(cel), zaznacz)
    @staticmethod
    def to_samo(a, b): return a == b if isinstance(a, str) or isinstance(b, str) else a.equal(b)
    def wstecz(self):
        if self.hist: self.przod.append(self.gdzie); self.idz(self.hist.pop(), True)
    def dalej(self):
        if self.przod: self.hist.append(self.gdzie); self.idz(self.przod.pop(), True)
    def wyzej(self): r = self.gdzie.get_parent() if isinstance(self.gdzie, Gio.File) else Gio.File.new_for_path(GLib.get_home_dir()); r and self.idz(r, zaznacz=self.gdzie if isinstance(self.gdzie, Gio.File) else None)
    def okruszki(self):
        while (x := self.okr.get_first_child()): self.okr.remove(x)
        if isinstance(self.gdzie, str): cz = [({'zdjecia': _('Wszystkie zdjęcia'), 'ostatnie': _('Ostatnie')}[self.gdzie], self.gdzie)]
        else:
            cz, f, dom = [], self.gdzie, Gio.File.new_for_path(GLib.get_home_dir()); dy = {x.get_root().get_uri(): x.get_name() for x in Gio.VolumeMonitor.get().get_mounts()}
            while f:
                if f.equal(dom): cz.insert(0, (_('Folder domowy'), f)); break
                if f.get_uri() in dy: cz.insert(0, (dy[f.get_uri()], f)); break
                r = f.get_parent(); cz.insert(0, (f.get_basename() if r else _('Dysk systemowy') if f.is_native() else f.get_uri(), f)); f = r
        for n, (t, f) in enumerate(cz):
            n and self.okr.append(Gtk.Label(label='›', css_classes=['miedzy'])); b = Gtk.Button(css_classes=['flat'] + (['teraz'] if n == len(cz) - 1 else [])); b.set_child(Gtk.Label(label=t, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=22)); b.connect('clicked', lambda _b, f=f: self.idz(f)); self.okr.append(b)
        GLib.timeout_add(60, lambda: (lambda a: a.set_value(a.get_upper()))(self.okr_s.get_hadjustment()) and False)
    # ---------------------------------------------------------------- czytanie folderow
    def zbierz(self, cel):
        if cel == 'ostatnie':
            w = []
            for r in sorted(Gtk.RecentManager.get_default().get_items(), key=lambda r: -max(r.get_visited().to_unix(), r.get_modified().to_unix())):
                f = Gio.File.new_for_uri(r.get_uri())
                try: i = f.query_info(ATR, 0, None)
                except GLib.Error: continue   # juz go nie ma
                w.append(Plik(f, i)); w[-1].kolej = len(w)
                if len(w) >= 150: break
            return w
        if cel == 'zdjecia':
            K = GLib.UserDirectory; kat = list(dict.fromkeys(os.path.realpath(s) for k in (K.DIRECTORY_PICTURES, K.DIRECTORY_DOWNLOAD, K.DIRECTORY_DESKTOP, K.DIRECTORY_DOCUMENTS) if (s := GLib.get_user_special_dir(k)) and os.path.realpath(s) != os.path.realpath(GLib.get_home_dir()))); w = []; do = time.monotonic() + 6
            dom = GLib.get_home_dir()   # z folderu domowego tylko to, co lezy w nim luzem
            for g in [*kat, dom]:
                for r, d, p in os.walk(g):
                    d[:] = [x for x in d if not x.startswith('.') and x not in ('node_modules', '__pycache__')] if g != dom and r[len(g):].count('/') < 5 else []
                    for x in p:
                        if x.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif', '.heic', '.avif', '.bmp', '.tif', '.tiff', '.jfif')) and not x.startswith('.'):
                            try: w.append((os.stat(os.path.join(r, x)).st_mtime, os.path.join(r, x)))
                            except OSError: pass
                    if time.monotonic() > do or len(w) > 6000: break
            o = []
            for n, (_c, s) in enumerate(sorted(w, reverse=True)[:1500]):
                f = Gio.File.new_for_path(s)
                try: o.append(Plik(f, f.query_info(ATR, 0, None))); o[-1].kolej = n
                except GLib.Error: pass
            return o
        e = cel.enumerate_children(ATR, 0, None); w = []
        while (i := e.next_file(None)): w.append(Plik(e.get_child(i), i))
        e.close(None); return w
    def czytaj(self, f, zaznacz=None):
        self.nr += 1; n = self.nr; self.zazn = zaznacz; GLib.timeout_add(260, lambda: n == self.nr and self.czeka and self.stos.set_visible_child_name('praca') and False); self.czeka = True
        def praca():
            try: w = f()
            except GLib.Error as e: w = e
            except OSError as e: w = e
            GLib.idle_add(lambda: n == self.nr and self.wczytane(w) and False)
        threading.Thread(target=praca, daemon=True).start()
    def wczytane(self, w):
        self.czeka = False
        if isinstance(w, Exception): self.wszystko = []; self.sklad.remove_all(); self.pusto.set_title(_('Nie można otworzyć tego folderu')); self.pusto.set_description(getattr(w, 'message', str(w))); self.pusto.set_icon_name('dialog-warning-symbolic'); self.stos.set_visible_child_name('pusto'); return
        self.wszystko = w; self.pokaz()
    def pokaz(self):
        k = {'nazwa': lambda p: p.klucz, 'czas': lambda p: p.czas, 'rozmiar': lambda p: p.roz, 'typ': lambda p: (p.typ, p.klucz)}[self.sort]; w = [p for p in self.wszystko if (self.ukryte or not (p.i.get_is_hidden() or p.nazwa.startswith('.'))) and (p.kat or not self.kat_tryb and (not self.filtr or pasuje(self.filtr, p.i)))]
        if isinstance(self.gdzie, str) and not self.b_szu.get_active() and self.sort == 'nazwa': w.sort(key=lambda p: getattr(p, 'kolej', 0), reverse=self.malej)   # najnowsze na poczatku
        else: w.sort(key=k, reverse=self.malej != (self.sort in ('czas', 'rozmiar') and False)); w.sort(key=lambda p: not p.kat)
        self.sklad.splice(0, self.sklad.get_n_items(), w)
        if not w: self.pusto.set_icon_name('folder-open-symbolic'); self.pusto.set_title(_('Nic nie znaleziono') if self.b_szu.get_active() else _('Nie ma tu jeszcze zdjęć') if self.gdzie == 'zdjecia' else _('Pusto')); self.pusto.set_description(_('Tutaj pokażą się zdjęcia z Obrazów, Pobranych, Pulpitu i Dokumentów. Inny folder wybierzesz z lewej strony.') if self.gdzie == 'zdjecia' and not self.b_szu.get_active() else '' if not self.wszystko or self.kat_tryb else _('Są tu inne pliki, ale tego rodzaju nie można teraz wybrać.')); self.stos.set_visible_child_name('pusto')
        else: self.naglowki.set_visible(True); self.stos.set_visible_child_name(self.widok); z = next((n for n, p in enumerate(w) if self.zazn and p.f.equal(self.zazn)), -1) if self.zazn else -1; z >= 0 and self.wyb.select_item(z, True); GLib.idle_add(lambda: ((self.siatka if self.widok == 'siatka' else self.lista).scroll_to(max(0, z), Gtk.ListScrollFlags.FOCUS if self.tryb != 'zapis' and not self.b_szu.get_active() else Gtk.ListScrollFlags.NONE, None) if self.sklad.get_n_items() else None) and False)
        self.zaznaczono()
    def uklad(self, **z): [setattr(self, k, v) for k, v in z.items()]; 'ukryte' in z or zapisz_stan(sort=self.sort, malej=self.malej); self.pokaz()
    def zmien_widok(self): self.widok = 'lista' if self.widok == 'siatka' else 'siatka'; self.b_wid.set_icon_name('view-list-symbolic' if self.widok == 'siatka' else 'view-grid-symbolic'); zapisz_stan(widok=self.widok); self.sklad.get_n_items() and self.stos.set_visible_child_name(self.widok)
    # ---------------------------------------------------------------- szukanie
    def szukanie(self, tak):
        self.gora.set_visible_child_name('szukaj' if tak else 'sciezka')
        if tak: self.szuk.grab_focus()
        else: self.szuk.set_text(''); self.gdzie is not None and self.czytaj(lambda c=self.gdzie: self.zbierz(c))
    def odswiez_szukanie(self):
        q = self.szuk.get_text().strip()
        if not self.b_szu.get_active() or q[:1] in ('/', '~'): return
        if not q: self.czytaj(lambda c=self.gdzie: self.zbierz(c)); return
        baza = self.wszystko if isinstance(self.gdzie, str) else None; cel = self.gdzie; sl = q.casefold().split(); n = self.nr + 1; kat = self.kat_tryb
        def f():
            if baza is not None: return [p for p in baza if all(s in p.nazwa.casefold() for s in sl)]
            w, do, k = [], time.monotonic() + 5, [cel]
            while k and time.monotonic() < do and len(w) < 400 and self.nr == n:
                try: e = k.pop(0).enumerate_children(ATR, Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, None)
                except GLib.Error: continue
                while (i := e.next_file(None)):
                    if i.get_is_hidden(): continue
                    f = e.get_child(i); d = i.get_file_type() == Gio.FileType.DIRECTORY; d and k.append(f)
                    if (d or not kat) and all(s in (i.get_display_name() or '').casefold() for s in sl): w.append(Plik(f, i))
            return w
        self.czytaj(f)
    def enter_szukaj(self):
        q = self.szuk.get_text().strip()
        if q[:1] in ('/', '~'): self.idz_do_pliku(Gio.File.new_for_path(os.path.expanduser(q))); return
        if self.sklad.get_n_items(): self.wyb.select_item(0, True); self.zatwierdz()
    def idz_do_pliku(self, f):
        t = f.query_file_type(0, None)
        if t == Gio.FileType.DIRECTORY: self.idz(f)
        elif t != Gio.FileType.UNKNOWN: self.idz(f.get_parent(), zaznacz=f)
        else: self.opis.set_label(_('Nie ma takiego miejsca'))
    # ---------------------------------------------------------------- kafelki i wiersze
    def kafle(self):
        fa = Gtk.SignalListItemFactory()
        def zaloz(_f, li):
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7, width_request=124); o = Gtk.Overlay(height_request=92, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER); s = Gtk.Box(height_request=92, width_request=120, halign=Gtk.Align.CENTER); v.obr = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, can_shrink=True, css_classes=['miniatura'], overflow=Gtk.Overflow.HIDDEN, halign=Gtk.Align.FILL, valign=Gtk.Align.FILL); v.ram = Adw.Bin(); v.kl = Gtk.Overlay(child=v.ram, halign=Gtk.Align.CENTER, valign=Gtk.Align.END, hexpand=True, visible=False); v.kl.add_overlay(v.obr); v.iko = Gtk.Image(pixel_size=76, hexpand=True, valign=Gtk.Align.END); s.append(v.kl); s.append(v.iko); o.set_child(s); v.film = Gtk.Image(icon_name='media-playback-start-symbolic', pixel_size=14, css_classes=['film'], halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, visible=False); o.add_overlay(v.film)
            v.naz = Gtk.Label(wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, lines=2, ellipsize=Pango.EllipsizeMode.MIDDLE, justify=Gtk.Justification.CENTER, max_width_chars=15, css_classes=['nazwa'], valign=Gtk.Align.START); v.append(o); v.append(v.naz); li.set_child(v)
        def wiaz(_f, li):
            v, p = li.get_child(), li.get_item(); v.p = p; v.naz.set_label(p.nazwa); li.get_child().set_tooltip_text(p.nazwa if len(p.nazwa) > 28 else None); v.iko.set_from_gicon(p.ikona()); v.iko.set_visible(True); v.kl.set_visible(False); v.film.set_visible(False)
            def mam(t, v=v, p=p):
                if t and v.p is p: s = min(1, 124 / t.get_width(), 92 / t.get_height()); v.ram.set_size_request(max(1, int(t.get_width() * s)), max(1, int(t.get_height() * s))); v.obr.set_paintable(t); v.kl.set_visible(True); v.iko.set_visible(False); v.film.set_visible(p.typ.startswith('video/'))
            if p.ma_miniature(): MIN.daj(p, mam)
        fa.connect('setup', zaloz); fa.connect('bind', wiaz); fa.connect('unbind', lambda _f, li: setattr(li.get_child(), 'p', None)); return fa
    def wiersze(self):
        fa = Gtk.SignalListItemFactory()
        def zaloz(_f, li): b = Gtk.Box(spacing=12); b.iko = Gtk.Image(pixel_size=28); b.naz = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.MIDDLE); b.dat = Gtk.Label(xalign=0, width_request=150, css_classes=['drobne']); b.roz = Gtk.Label(xalign=1, width_request=90, css_classes=['drobne', 'numeric']); [b.append(x) for x in (b.iko, b.naz, b.dat, b.roz)]; li.set_child(b)
        def wiaz(_f, li):
            b, p = li.get_child(), li.get_item(); b.p = p; b.naz.set_label(p.nazwa); b.iko.set_from_gicon(p.ikona()); b.dat.set_label(data(p.czas)); b.roz.set_label('' if p.kat else GLib.format_size(p.roz)); p.ma_miniature() and MIN.daj(p, lambda t, b=b, p=p: t and b.p is p and b.iko.set_from_paintable(t))
        fa.connect('setup', zaloz); fa.connect('bind', wiaz); fa.connect('unbind', lambda _f, li: setattr(li.get_child(), 'p', None)); return fa
    # ---------------------------------------------------------------- wybor
    def zaznaczone(self): b = self.wyb.get_selection(); return [self.sklad.get_item(b.get_nth(n)) for n in range(b.get_size())]
    def zaznaczono(self):
        w = self.zaznaczone(); pl = [p for p in w if not p.kat]; self.przycisk_stan()
        if self.tryb == 'zapis' and len(pl) == 1: self.nazwa.set_text(pl[0].nazwa)
        self.opis.set_label('' if self.tryb == 'zapis' else (w[0].nazwa if len(w) == 1 and self.kat_tryb else _('Wybrane: {}').format(len(w)) + (f' · {GLib.format_size(sum(p.roz for p in pl))}' if pl else '')) if w and (self.wiele or self.kat_tryb) else _('Wybierzesz ten folder') if self.kat_tryb and isinstance(self.gdzie, Gio.File) else '')
        p = pl[0] if len(pl) == 1 and self.get_width() > 820 else None; self.pod.set_visible(bool(p)); self.w_pod = p
        if not p: return
        self.p_naz.set_label(p.nazwa); op = lambda d='': self.p_op.set_label('\n'.join(x for x in (Gio.content_type_get_description(p.typ), d, GLib.format_size(p.roz), data(p.czas)) if x)); op(); self.p_iko.set_from_gicon(p.ikona()); self.p_iko.set_visible(True); self.p_ram.set_visible(False)
        if p.ma_miniature():
            MIN.daj(p, lambda t: t and self.w_pod is p and (self.p_obr.set_paintable(t), self.p_ram.set_visible(True), self.p_iko.set_visible(False)), 512)
            if p.typ.startswith('image/'):
                def wym():
                    try:
                        from PIL import Image
                        with Image.open(p.f.get_path()) as o: s = o.size
                    except (OSError, ValueError, SyntaxError): return
                    GLib.idle_add(lambda: self.w_pod is p and op(f'{s[0]} × {s[1]}') and False)
                MIN.praca.submit(wym)
    def przycisk_stan(self):
        n = self.nazwa.get_text().strip(); w = self.zaznaczone() if hasattr(self, 'wyb') else []
        self.ok.set_sensitive(bool(n) and '/' not in n and isinstance(self.gdzie, Gio.File) if self.tryb == 'zapis' else bool(w) or isinstance(self.gdzie, Gio.File) if self.kat_tryb else bool(w))
    def aktywuj(self, p):
        if p.kat: self.idz(p.f)
        elif self.tryb == 'zapis': self.nazwa.set_text(p.nazwa); self.zatwierdz()
        else: self.oddaj([p.f])
    def zatwierdz(self):
        w = self.zaznaczone()
        if self.tryb == 'zapis':
            n = self.nazwa.get_text().strip()
            if not n or '/' in n or not isinstance(self.gdzie, Gio.File): return
            f = self.gdzie.get_child(n)
            if f.query_file_type(0, None) == Gio.FileType.DIRECTORY: self.idz(f); return
            if f.query_exists(None):
                d = Adw.AlertDialog(heading=_('Zastąpić „{}”?').format(n), body=_('Plik o tej nazwie już tu jest. Jego zawartość zostanie zastąpiona.')); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zastąp')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE); d.connect('response', lambda _d, r: r == 'tak' and self.oddaj([f])); d.present(self); return
            self.oddaj([f]); return
        if self.kat_tryb: self.oddaj([p.f for p in w] or ([self.gdzie] if isinstance(self.gdzie, Gio.File) else None)); return
        if len(w) == 1 and w[0].kat: self.idz(w[0].f); return
        pl = [p.f for p in w if not p.kat]; pl and self.oddaj(pl)
    def oddaj(self, pliki):
        if self.oddane: return True
        self.oddane = True; self.nr += 1
        if pliki: k = pliki[0] if self.kat_tryb else pliki[0].get_parent(); isinstance(self.gdzie, Gio.File) and k and zapisz_stan(**{'folder_' + self.rodz: k.get_uri()})
        self.wynik_wyborow = [(i, op[w.get_selected()] if op else 'true' if w.get_active() else 'false') for i, w, op in self.wybory]; self.koniec(pliki); pliki and self.close(); return True
    def nowy_folder(self):
        d = Adw.AlertDialog(heading=_('Nowy folder')); e = Gtk.Entry(text=_('Nowy folder'), activates_default=True); d.set_extra_child(e); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Utwórz')); d.set_default_response('tak'); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED)
        def odp(_d, r):
            n = e.get_text().strip()
            if r != 'tak' or not n or '/' in n: return
            f = self.gdzie.get_child(n)
            try: f.make_directory(None); self.idz(f)
            except GLib.Error as x: self.opis.set_label(x.message)
        d.connect('response', odp); d.present(self); e.grab_focus()
    def klawisz(self, _c, kod, _s, st):
        z, ctrl, alt = Gdk.keyval_name(kod) or '', st & Gdk.ModifierType.CONTROL_MASK, st & Gdk.ModifierType.ALT_MASK; pole = isinstance(self.get_focus(), Gtk.Text)
        if z == 'Escape': self.b_szu.set_active(False) if self.b_szu.get_active() else self.close(); return True
        if alt and z in ('Left', 'Right', 'Up'): {'Left': self.wstecz, 'Right': self.dalej, 'Up': self.wyzej}[z](); return True
        if ctrl and z in ('l', 'f'): self.b_szu.set_active(True); z == 'l' and isinstance(self.gdzie, Gio.File) and self.gdzie.get_path() and (self.szuk.set_text(self.gdzie.get_path().rstrip('/') + '/'), self.szuk.set_position(-1)); return True
        if ctrl and z == 'h': self.activate_action('wybor.ukryte', None); return True
        if pole or ctrl or alt: return False
        if z == 'BackSpace': self.wyzej(); return True
        u = Gdk.keyval_to_unicode(kod)
        if u and chr(u).isprintable() and not chr(u).isspace(): self.b_szu.set_active(True); self.szuk.set_text(chr(u)); self.szuk.set_position(-1); return True
        return False

class Dialog:
    """Zamiennik Gtk.FileDialog: te same metody i ten sam sposob oddawania wyniku."""
    def __init__(self, title=None, default_filter=None, filters=None, initial_folder=None, initial_name=None, initial_file=None, accept_label=None, modal=True): self.t, self.fd, self.fl, self.k, self.n, self.pl, self.ac = title, default_filter, filters, initial_folder, initial_name, initial_file, accept_label
    def set_title(self, t): self.t = t
    def set_default_filter(self, f): self.fd = f
    def set_filters(self, f): self.fl = f
    def set_initial_folder(self, f): self.k = f
    def set_initial_name(self, n): self.n = n
    def set_initial_file(self, f): self.pl = f
    def set_accept_label(self, t): self.ac = t
    def _start(self, tryb, rodzic, cb):
        f = [self.fl.get_item(n) for n in range(self.fl.get_n_items())] if isinstance(self.fl, Gio.ListModel) else list(self.fl or []); self._o = Okno(tryb, self.t, lambda w: GLib.idle_add(lambda: cb(self, w) and False), rodzic, f, self.fd, self.k or self.pl and self.pl.get_parent(), self.n or self.pl and self.pl.get_basename() or '', self.ac); self._o.present()
    def open(self, r, _c, cb): self._start('plik', r, cb)
    def open_multiple(self, r, _c, cb): self._start('pliki', r, cb)
    def save(self, r, _c, cb): self._start('zapis', r, cb)
    def select_folder(self, r, _c, cb): self._start('folder', r, cb)
    def select_multiple_folders(self, r, _c, cb): self._start('foldery', r, cb)
    @staticmethod
    def _wynik(w):
        if not w: raise GLib.Error.new_literal(Gtk.dialog_error_quark(), 'Dismissed by user', Gtk.DialogError.DISMISSED)
        return w
    def open_finish(self, w): return self._wynik(w)[0]
    save_finish = select_folder_finish = open_finish
    def open_multiple_finish(self, w): m = Gio.ListStore(item_type=Gio.File); [m.append(f) for f in self._wynik(w)]; return m
    select_multiple_folders_finish = open_multiple_finish
