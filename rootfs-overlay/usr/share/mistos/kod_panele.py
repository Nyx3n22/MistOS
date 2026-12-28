"""Lewa strona MistCode: pliki projektu z tworzeniem i zmiana nazw w miejscu, szukanie we wszystkich plikach, Git, a takze paleta polecen i ekran startowy."""
import json, os, re, shutil, subprocess, threading
from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, Pango
import kod_jezyki as J
from tlumaczenia import _
from wspolne import blad, na_okno, w_tle, Wybor

UKRYJ = {'node_modules', '__pycache__', '.git', '.venv', 'venv', '.idea', '.vscode', 'target', 'dist', '.mypy_cache'}
OSTATNIE = os.path.join(GLib.get_user_data_dir(), 'mistos', 'kod', 'ostatnie.json')
def projekty():
    """Domyslne miejsce na kod: Dokumenty/Projekty."""
    k = os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or GLib.get_home_dir(), _('Projekty')); os.makedirs(k, exist_ok=True); return k
def ladna(p):
    """/home/ola/Dokumenty/Projekty/a.py -> Dokumenty › Projekty › a.py"""
    d = GLib.get_home_dir(); return '  ›  '.join((p[len(d):] if p.startswith(d + '/') else p).strip('/').split('/')) or '/'
def krotka(p):
    """Dwa ostatnie foldery; reszta jest w dymku. Zdania uciete w srodku slowa zle sie czyta."""
    c = ladna(p).split('  ›  '); return ' › '.join(c if len(c) < 3 else ['…'] + c[-2:])
def czytaj_ostatnie():
    try: return [p for p in json.load(open(OSTATNIE, encoding='utf-8')) if os.path.exists(p)][:12]
    except (OSError, ValueError): return []
def zapamietaj(p):
    if not p: return
    os.makedirs(os.path.dirname(OSTATNIE), exist_ok=True); w = [p] + [x for x in czytaj_ostatnie() if x != p]
    with open(OSTATNIE, 'w', encoding='utf-8') as f: json.dump(w[:12], f)
def ikona_pliku(n): return Gio.content_type_get_icon(Gio.content_type_guess(n, None)[0])
def guz(ik, op, f=None, akcja=None):
    b = Gtk.Button(icon_name=ik, tooltip_text=op, css_classes=['flat'], action_name=akcja); f and b.connect('clicked', lambda _x: f()); return b

class Wezel(GObject.Object):
    """Plik albo folder w drzewie. tryb: None, 'plik' i 'kat' (wlasnie powstaje) albo 'nazwa' (zmiana nazwy)."""
    def __init__(self, f, nazwa, kat, ikona=None, tryb=None): super().__init__(); self.f, self.nazwa, self.kat, self.ikona, self.tryb, self.po = f, nazwa, kat, ikona, tryb, None
def klucz(w): return (not w.kat, GLib.utf8_collate_key_for_filename(w.nazwa.casefold(), -1))
def spis(f):
    w = []
    try:
        for i in f.enumerate_children('standard::name,standard::display-name,standard::type,standard::icon,standard::is-hidden', 0, None):
            k = i.get_file_type() == Gio.FileType.DIRECTORY
            if i.get_name() not in UKRYJ and not (i.get_is_hidden() and k): w.append(Wezel(f.get_child(i.get_name()), i.get_display_name(), k, i.get_icon()))
    except GLib.Error: pass   # brak dostepu do folderu
    return sorted(w, key=klucz)[:2000]
def zawartosc(f):
    """Lista plikow folderu, ktora sama nadaza za zmianami na dysku; rozwiniete foldery zostaja rozwiniete."""
    m = Gio.ListStore(item_type=Wezel); m.splice(0, 0, spis(f)); m.f = f; m.czeka = 0
    def nadgon():
        m.czeka = 0; nowe = {w.f.get_uri(): w for w in spis(f)}; k = 0
        while k < m.get_n_items():
            w = m.get_item(k)
            if w.tryb is None and w.f.get_uri() not in nowe: m.remove(k)
            else: w.f and nowe.pop(w.f.get_uri(), None); k += 1
        for w in nowe.values(): k = next((i for i in range(m.get_n_items()) if (x := m.get_item(i)).tryb is None and klucz(x) > klucz(w)), m.get_n_items()); m.insert(k, w)
        return False
    m.nadgon = nadgon
    try: m.mon = f.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None); m.mon.connect('changed', lambda _m, _a, _b, e: e not in (Gio.FileMonitorEvent.CHANGED, Gio.FileMonitorEvent.CHANGES_DONE_HINT, Gio.FileMonitorEvent.ATTRIBUTE_CHANGED) and not m.czeka and setattr(m, 'czeka', GLib.timeout_add(200, nadgon)))
    except GLib.Error: m.mon = None
    return m

class Pliki(Gtk.Box):
    def __init__(self, okno):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['drzewo']); self.o = okno; self.stan_git = {}; self.zywe = {}; self.korzen = None
        self.tyt = Gtk.Label(xalign=0, css_classes=['panel-tytul'], hexpand=True, ellipsize=Pango.EllipsizeMode.END); h = Gtk.Box(spacing=1, css_classes=['panel-gora']); [h.append(x) for x in (self.tyt, guz('document-new-symbolic', _('Nowy plik'), lambda: self.nowy('plik')), guz('folder-new-symbolic', _('Nowy folder'), lambda: self.nowy('kat')), guz('view-refresh-symbolic', _('Odśwież'), self.odswiez), guz('go-top-symbolic', _('Zwiń foldery'), self.zwin))]; self.gora = h; self.append(h)
        f = Gtk.SignalListItemFactory(); f.connect('setup', self.zaloz); f.connect('bind', self.wiaz); f.connect('unbind', lambda _f, li: self.zywe.pop(li, None)); self.l = Gtk.ListView(factory=f, single_click_activate=False); self.l.connect('activate', self.klik); self.sc = Gtk.ScrolledWindow(child=self.l, vexpand=True); self.append(self.sc)
        self.pusto = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_start=16, margin_end=16, margin_top=12); self.pusto.append(Gtk.Label(label=_('Nie otwarto jeszcze folderu.'), wrap=True, xalign=0, css_classes=['dim-label'])); [self.pusto.append(Gtk.Button(label=t, action_name=a)) for t, a in ((_('Otwórz folder'), 'win.folder'), (_('Nowy projekt'), 'win.projekt'))]; self.append(self.pusto)
        g = Gtk.GestureClick(button=3); g.connect('pressed', lambda _g, _n, x, y: self.korzen and self.menu(self.sc, None, x, y)); self.sc.add_controller(g)
        k = Gtk.EventControllerKey(); k.connect('key-pressed', self.klawisz); self.l.add_controller(k); self.ustaw(None)
    def zaloz(self, _f, li):
        b = Gtk.Box(spacing=7); e = Gtk.TreeExpander(child=b); b.im = Gtk.Image(pixel_size=18); b.n = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE, hexpand=True); b.p = Gtk.Entry(hexpand=True, css_classes=['nazwa-w-drzewie'], visible=False); b.g = Gtk.Label(css_classes=['litera-git']); [b.append(x) for x in (b.im, b.n, b.p, b.g)]; li.set_child(e)
        g = Gtk.GestureClick(button=3); g.connect('pressed', lambda g, _n, x, y: (g.set_state(Gtk.EventSequenceState.CLAIMED), self.menu(e, li.get_item(), x, y))); e.add_controller(g); g = Gtk.GestureClick(button=1); g.connect('released', lambda _g, n, _x, _y: n == 1 and li.get_item() and li.get_item().get_item().tryb is None and self.klik(self.l, li.get_position())); b.add_controller(g)
        b.p.connect('activate', lambda _p: self.gotowe(li, True)); b.p.connect('changed', lambda p: b.im.set_from_gicon(ikona_pliku(p.get_text() or 'x.txt')) if li.get_item() and li.get_item().get_item().tryb == 'plik' else None); f = Gtk.EventControllerFocus(); f.connect('leave', lambda _x: self.gotowe(li, bool(b.p.get_text().strip()))); b.p.add_controller(f)
        k = Gtk.EventControllerKey(); k.connect('key-pressed', lambda _c, kv, _k, _s: kv == Gdk.KEY_Escape and (self.gotowe(li, False), True)[1]); b.p.add_controller(k)
    def wiaz(self, _f, li):
        r = li.get_item(); w = r.get_item(); e = li.get_child(); e.set_list_row(r); b = e.get_child(); b.im.set_from_gicon(w.ikona or Gio.ThemedIcon.new('folder') if w.kat else ikona_pliku(w.nazwa or 'x.txt')); b.n.set_label(w.nazwa); b.n.set_visible(not w.tryb); b.p.set_visible(bool(w.tryb)); self.zywe[li] = (b, w); self.koloruj(b, w)
        if w.tryb: b.p.set_text(w.nazwa); GLib.idle_add(lambda: (b.p.grab_focus(), b.p.select_region(0, w.nazwa.rfind('.') if '.' in w.nazwa[1:] and not w.kat else -1)) and False)
    def koloruj(self, b, w):
        s = self.stan_git.get(w.f.get_path(), '') if w.f else ''; b.g.set_label('•' if w.kat and s else s)
        for k in ('git-m', 'git-n'): (b.n.add_css_class if s and k == ('git-n' if s == 'U' else 'git-m') else b.n.remove_css_class)(k); (b.g.add_css_class if s and k == ('git-n' if s == 'U' else 'git-m') else b.g.remove_css_class)(k)
    def git(self, stan):
        if stan != self.stan_git: self.stan_git = stan; [self.koloruj(b, w) for b, w in self.zywe.values()]
    def ustaw(self, f):
        self.f = f; self.tyt.set_label(f.get_basename() or '/' if f else _('Pliki')); [x.set_visible(bool(f)) for x in (self.sc, *list(self.przyciski()))]; self.pusto.set_visible(not f)
        if not f: self.l.set_model(None); self.korzen = None; return
        self.korzen = zawartosc(f); self.m = Gtk.TreeListModel.new(self.korzen, False, False, lambda w: zawartosc(w.f) if w.kat and not w.tryb else None); self.wyb = Gtk.SingleSelection(model=self.m, autoselect=False, can_unselect=True); self.l.set_model(self.wyb)
    def przyciski(self):
        x = self.tyt.get_next_sibling()
        while x: yield x; x = x.get_next_sibling()
    def wiersze(self): return [self.m.get_item(i) for i in range(self.m.get_n_items())] if self.korzen else []
    def odswiez(self): self.korzen and self.korzen.nadgon(); [r.get_children().nadgon() for r in self.wiersze() if r.get_expanded() and r.get_children()]; self.o.git_sprawdz()
    def zwin(self): [r.set_expanded(False) for r in self.wiersze() if r.get_expanded()]
    def klik(self, _l, n):
        r = self.m.get_item(n); w = r and r.get_item()
        if not w or w.tryb: return
        self.wyb.set_selected(n)
        if w.kat: r.set_expanded(not r.get_expanded())
        else: self.o.otworz(w.f); self.o.waskie and self.o.pokaz_bok(False)
    def pokaz(self, f):
        """Zaznacza w drzewie plik otwarty w edytorze, jesli jego folder jest rozwiniety."""
        if self.korzen: k = next((i for i, r in enumerate(self.wiersze()) if r.get_item().f and r.get_item().f.equal(f)), None); k is not None and self.wyb.set_selected(k)
    def wybrany(self): return self.wyb.get_selected_item() if self.korzen else None
    # ------------------------------------------------ tworzenie i nazwy
    def nowy(self, co, r=None):
        """Pole z nazwa pojawia sie od razu w drzewie, w zaznaczonym folderze. Nazwa moze zawierac ukosniki: src/gra.py."""
        if not self.korzen: self.o.activate_action('win.folder' if co == 'plik' else 'win.projekt', None); return
        r = r or self.wybrany(); w = r and r.get_item()
        if r and not w.kat: r = r.get_parent()
        if r: r.set_expanded(True)
        m = r.get_children() if r else self.korzen; n = Wezel(None, '', co == 'kat', None, co); n.m = m; k = 0 if co == 'kat' else next((i for i in range(m.get_n_items()) if not m.get_item(i).kat), m.get_n_items()); m.insert(k, n)
    def nazwij(self, r):
        w = r.get_item(); rodz = r.get_parent(); m = rodz.get_children() if rodz else self.korzen
        for i in range(m.get_n_items()):
            if m.get_item(i) is w: n = Wezel(w.f, w.nazwa, w.kat, w.ikona, 'nazwa'); n.m = m; m.splice(i, 1, [n]); break
    def gotowe(self, li, tak):
        r = li.get_item(); w = r and r.get_item()
        if not w or not w.tryb or w.po: return
        t = li.get_child().get_child().p.get_text().strip().strip('/'); w.po = True; tryb, w.tryb = w.tryb, 'koniec'; m = w.m; k = next((i for i in range(m.get_n_items()) if m.get_item(i) is w), None); k is not None and m.remove(k)
        try:
            if tak and t and tryb in ('plik', 'kat'):
                c = m.f.resolve_relative_path(t); p = c if tryb == 'kat' else c.get_parent(); p.query_exists(None) or p.make_directory_with_parents(None)
                if tryb == 'plik':
                    if c.query_exists(None): raise GLib.GError(_('Plik {} już istnieje.').format(t))
                    c.create(Gio.FileCreateFlags.NONE, None).close(None); self.o.otworz(c)
            elif tak and t and tryb == 'nazwa' and t != w.nazwa:
                nowy = w.f.set_display_name(t.replace('/', '-'), None); self.o.przeniesiony(w.f, nowy)
        except GLib.Error as e: blad(self.o, _('Nie udało się'), e.message)
        m.nadgon(); self.o.git_sprawdz()
    def klawisz(self, _c, kv, _k, _s):
        r = self.wybrany()
        if not r or r.get_item().tryb: return False
        if kv == Gdk.KEY_F2: self.nazwij(r); return True
        if kv == Gdk.KEY_Delete: self.usun(r.get_item()); return True
        return False
    def usun(self, w):
        try: w.f.trash(None); self.o.dymek(_('W koszu: {}').format(w.nazwa)); self.odswiez()
        except GLib.Error as e: blad(self.o, _('Nie udało się usunąć'), e.message)
    def powiel(self, w):
        b, e = os.path.splitext(w.nazwa); r = w.f.get_parent(); n = r.get_child(f'{b} ({_("kopia")}){e}'); i = 2
        while n.query_exists(None): n = r.get_child(f'{b} ({_("kopia")} {i}){e}'); i += 1
        try: shutil.copytree(w.f.get_path(), n.get_path()) if w.kat else w.f.copy(n, 0, None, None, None)
        except (GLib.Error, OSError) as e: blad(self.o, _('Nie udało się'), str(e))
    def menu(self, przy, r, x, y):
        w = r.get_item() if r else None
        if w and w.tryb: return
        p = Gtk.Popover(has_arrow=False, halign=Gtk.Align.START); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['menu-drzewa']); s = w.f.get_path() if w else self.f.get_path(); C = lambda c: lambda: subprocess.Popen(['mistos-plik', c, s], start_new_session=True); r and self.wyb.set_selected(r.get_position())
        if not r: self.wyb.set_selected(Gtk.INVALID_LIST_POSITION)
        poz = ([(_('Uruchom'), '', C('uruchom')), (_('Uruchom jako administrator'), '', C('admin')), None] if w and not w.kat and J.uruchamialny(w.nazwa) else []) + [(_('Nowy plik'), '', lambda: self.nowy('plik', r)), (_('Nowy folder'), '', lambda: self.nowy('kat', r)), None] + ([(_('Zmień nazwę'), 'F2', lambda: self.nazwij(r)), (_('Utwórz kopię'), '', lambda: self.powiel(w)), (_('Przenieś do kosza'), 'Del', lambda: self.usun(w)), None] if w else []) + [(_('Kopiuj ścieżkę'), '', lambda: (self.get_clipboard().set(s), self.o.dymek(_('Skopiowano')))), (_('Szukaj w tym folderze'), '', lambda: self.o.szukaj_w(s)) if not w or w.kat else None, (_('Pokaż w Plikach'), '', lambda: Gtk.FileLauncher(file=w.f if w else self.f).open_containing_folder(self.o, None, None))] + ([(_('Właściwości'), '', C('wlasciwosci'))] if w else [])
        ost = None
        for q in poz:
            if q is None:
                if ost: b.append(Gtk.Separator(margin_top=4, margin_bottom=4))
                ost = None; continue
            t, sk, f = q; z = Gtk.Box(spacing=18); z.append(Gtk.Label(label=t, xalign=0, hexpand=True)); sk and z.append(Gtk.Label(label=sk, css_classes=['dim-label'])); g = Gtk.Button(child=z, css_classes=['flat']); g.connect('clicked', lambda _x, f=f: (p.popdown(), f())); b.append(g); ost = q
        p.set_child(b); p.set_parent(przy); q = Gdk.Rectangle(); q.x, q.y, q.width, q.height = int(x), int(y), 1, 1; p.set_pointing_to(q); p.connect('closed', lambda _x: GLib.idle_add(lambda: p.unparent() and False)); p.popup()

def pliki_folderu(kat, ile=20000):
    w = []
    for d, kk, pp in os.walk(kat):
        kk[:] = sorted(k for k in kk if k not in UKRYJ and not k.startswith('.')); w += [os.path.join(d, p) for p in sorted(pp)]
        if len(w) > ile: break
    return w[:ile]
class Szukaj(Gtk.Box):
    """Szukanie i zamiana we wszystkich plikach folderu (Ctrl+Shift+F)."""
    def __init__(self, okno):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['drzewo']); self.o = okno; self.nr = 0; self.t = 0; self.kat = None; h = Gtk.Box(css_classes=['panel-gora']); self.tyt = Gtk.Label(label=_('Szukaj w plikach'), xalign=0, hexpand=True, css_classes=['panel-tytul'], ellipsize=Pango.EllipsizeMode.END); h.append(self.tyt); self.append(h); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=12, margin_end=12, margin_bottom=8)
        r = Gtk.Box(spacing=4); self.e = Gtk.SearchEntry(placeholder_text=_('Szukaj'), hexpand=True); self.wlk, self.reg = Gtk.ToggleButton(label='Aa', tooltip_text=_('Rozróżniaj wielkie litery'), css_classes=['flat']), Gtk.ToggleButton(label='.*', tooltip_text=_('Wyrażenie regularne'), css_classes=['flat']); [r.append(x) for x in (self.e, self.wlk, self.reg)]; v.append(r); r = Gtk.Box(spacing=4); self.z = Gtk.Entry(placeholder_text=_('Zamień na'), hexpand=True); self.bz = Gtk.Button(label=_('Wszystkie'), sensitive=False); self.bz.connect('clicked', lambda _x: self.zamien()); r.append(self.z); r.append(self.bz); v.append(r); self.ile = Gtk.Label(xalign=0, css_classes=['dim-label'], wrap=True); v.append(self.ile); self.append(v)
        self.l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['wyniki']); self.l.connect('row-activated', lambda _l, r: self.o.otworz(Gio.File.new_for_path(r.p), r.w)); self.append(Gtk.ScrolledWindow(child=self.l, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); self.e.connect('search-changed', lambda _e: self.szukaj()); [x.connect('toggled', lambda _x: self.szukaj()) for x in (self.wlk, self.reg)]
    def wzor(self):
        t = self.e.get_text()
        if not t: return None
        try: return re.compile(t if self.reg.get_active() else re.escape(t), 0 if self.wlk.get_active() else re.I)
        except re.error: return None
    def szukaj(self):
        self.nr += 1; n = self.nr; w = self.wzor(); kat = self.kat or self.o.folder and self.o.folder.get_path(); self.tyt.set_label(_('Szukaj w plikach') + (f' · {os.path.basename(kat)}' if kat else ''))
        if not w or not kat: self.pokaz([], '' if kat else _('Najpierw otwórz folder.')); return
        def praca():
            r, ile = [], 0
            for p in pliki_folderu(kat):
                if n != self.nr or ile > 1500: break
                try:
                    if os.path.getsize(p) > 2_000_000: continue
                    b = open(p, 'rb').read()
                    if b'\0' in b[:4000]: continue
                    t = b.decode('utf-8', 'replace')
                except OSError: continue
                m = [(i + 1, l, x.start(), x.end()) for i, l in enumerate(t.splitlines()) if (x := w.search(l))]
                if m: r.append((p, m[:200])); ile += len(m)
            na_okno(lambda: n == self.nr and self.pokaz(r, _('Wyniki: {}, pliki: {}').format(ile, len(r)) if r else _('Nic nie znaleziono'), kat) and False)
        threading.Thread(target=praca, daemon=True).start()
    def pokaz(self, r, opis, kat=''):
        self.wyn = r; self.ile.set_label(opis); self.bz.set_sensitive(bool(r)); x = 0
        while (w := self.l.get_row_at_index(0)): self.l.remove(w)
        for p, m in r[:120]:
            b = Gtk.Box(spacing=7); b.append(Gtk.Image(gicon=ikona_pliku(p), pixel_size=16)); b.append(Gtk.Label(label=os.path.basename(p), xalign=0, css_classes=['heading'])); b.append(Gtk.Label(label=os.path.relpath(os.path.dirname(p), kat).replace('.', '', 1) if os.path.dirname(p) != kat else '', xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.START, css_classes=['dim-label'])); b.append(Gtk.Label(label=str(len(m)), css_classes=['dim-label'])); w = Gtk.ListBoxRow(child=b); w.p, w.w = p, m[0][0]; self.l.append(w)
            for nr, l, a, e in m[:25]:
                if x > 400: break
                x += 1; od = max(0, a - 18); E = GLib.markup_escape_text; w = Gtk.ListBoxRow(child=Gtk.Label(label=f"<span alpha='50%'>{nr}</span>  {E(l[od:a].lstrip())}<b>{E(l[a:e])}</b>{E(l[e:e + 60])}", use_markup=True, xalign=0, margin_start=23, ellipsize=Pango.EllipsizeMode.END, css_classes=['trafienie'])); w.p, w.w = p, nr; self.l.append(w)
    def zamien(self):
        w, na = self.wzor(), self.z.get_text(); nz = [k for k in self.o.wszystkie() if k.buf.get_modified() and any(k.lokalna == p for p, _m in self.wyn)]
        if nz: self.o.dymek(_('Najpierw zapisz otwarte pliki')); return
        d = Adw.AlertDialog(heading=_('Zamienić we wszystkich plikach?'), body=_('Pliki: {}. Poprzednie wersje znajdziesz we Właściwościach pliku.').format(len(self.wyn))); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zamień')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE)
        def odp(_d, r):
            if r != 'tak': return
            import wersje; ile = 0
            for p, _m in self.wyn:
                try:
                    t = open(p, encoding='utf-8', newline='').read(); n, k = w.subn(na if self.reg.get_active() else lambda _x: na, t)
                    if k: wersje.zachowaj(p); open(p, 'w', encoding='utf-8', newline='').write(n); ile += k
                except (OSError, UnicodeDecodeError, re.error): pass   # tylko do odczytu albo nie UTF-8
            self.o.dymek(_('Zamieniono: {}').format(ile)); [k.sprawdz_dysk() for k in self.o.wszystkie() if hasattr(k, 'sprawdz_dysk')]; self.szukaj()
        d.connect('response', odp); d.present(self.o)

def git(kat, *a, **k): return subprocess.run(['git', '-C', kat, *a], capture_output=True, text=True, env={**os.environ, 'LC_ALL': 'C.UTF-8', 'GIT_TERMINAL_PROMPT': '0'}, timeout=60, **k)
def git_stan(kat):
    """(galaz, {sciezka: litera}) albo None poza repozytorium; foldery ze zmianami tez maja litere."""
    if not shutil.which('git'): return None
    try: r = git(kat, 'status', '--porcelain=v1', '-b', '-z', '--untracked-files=normal'); gl = git(kat, 'rev-parse', '--show-toplevel').stdout.strip()
    except (OSError, subprocess.TimeoutExpired): return None
    if r.returncode: return None
    cz = r.stdout.split('\0'); gal = re.sub(r'^## (No commits yet on )?|\.\.\..*$', '', cz[0]); s = {}; i = 1
    while i < len(cz):
        x = cz[i]; i += 1
        if len(x) < 4: continue
        if x[0] in 'RC': i += 1
        l = 'U' if x[:2] == '??' else 'D' if 'D' in x[:2] else 'A' if x[0] == 'A' else 'M'; p = os.path.join(gl, x[3:].rstrip('/')); s[p] = l; d = os.path.dirname(p)
        while len(d) > len(gl): s.setdefault(d, l if l == 'U' else 'M'); d = os.path.dirname(d)
    return gal, s
class Git(Gtk.Box):
    """Zmiany w projekcie: co sie zmienilo, zapis wersji (commit), wyslanie i pobranie."""
    def __init__(self, okno):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['drzewo']); self.o = okno; h = Gtk.Box(css_classes=['panel-gora']); self.tyt = Gtk.Label(label='Git', xalign=0, hexpand=True, css_classes=['panel-tytul'], ellipsize=Pango.EllipsizeMode.END); h.append(self.tyt); self.b_pob, self.b_wys = guz('go-down-symbolic', _('Pobierz zmiany'), lambda: self.rob(['pull', '--ff-only'], _('Pobrano'))), guz('go-up-symbolic', _('Wyślij zmiany'), lambda: self.rob(['push'], _('Wysłano'))); h.append(self.b_pob); h.append(self.b_wys); self.append(h)
        self.v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_start=12, margin_end=12); self.append(self.v); self.op = Gtk.Entry(placeholder_text=_('Co się zmieniło?')); self.op.connect('activate', lambda _e: self.zapisz()); self.b = Gtk.Button(label=_('Zapisz wersję'), css_classes=['suggested-action']); self.b.connect('clicked', lambda _x: self.zapisz()); self.info = Gtk.Label(xalign=0, wrap=True, css_classes=['dim-label']); self.b_zal = Gtk.Button(); [self.v.append(x) for x in (self.op, self.b, self.info, self.b_zal)]; self.b_zal.connect('clicked', lambda _x: self.zaloz())
        self.l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['wyniki']); self.l.connect('row-activated', lambda _l, r: os.path.isfile(r.p) and self.o.otworz(Gio.File.new_for_path(r.p))); self.append(Gtk.ScrolledWindow(child=self.l, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); self.pokaz(None)
    def pokaz(self, s):
        self.s = s; jest = bool(shutil.which('git')); kat = self.o.folder and self.o.folder.get_path(); [x.set_visible(bool(s)) for x in (self.op, self.b, self.b_pob, self.b_wys)]; self.tyt.set_label(f'Git · {s[0]}' if s else 'Git'); self.b_zal.set_visible(not s and (bool(kat) or not jest)); self.b_zal.set_label(_('Utwórz repozytorium') if jest else _('Zainstaluj Git'))
        while (r := self.l.get_row_at_index(0)): self.l.remove(r)
        pl = [(p, l) for p, l in (s[1].items() if s else ()) if l in 'DU' or os.path.isfile(p)]; pl = [x for x in pl if x[1] == 'D' or not os.path.isdir(x[0]) or not any(p.startswith(x[0] + '/') for p, _l in pl)]
        self.info.set_label((_('Zmienione pliki: {}').format(len(pl)) if pl else _('Wszystko zapisane.')) if s else _('Git pamięta każdą zapisaną wersję projektu i pozwala do niej wrócić.') if jest else _('Do wersji projektu potrzebny jest program Git.')); self.b.set_sensitive(bool(pl))
        for p, l in sorted(pl)[:300]: b = Gtk.Box(spacing=7); b.append(Gtk.Image(gicon=ikona_pliku(p), pixel_size=16)); b.append(Gtk.Label(label=os.path.relpath(p, kat) if kat else p, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.START)); b.append(Gtk.Label(label=l, css_classes=['litera-git', 'git-n' if l == 'U' else 'git-m'], tooltip_text={'U': _('Nowy'), 'M': _('Zmieniony'), 'D': _('Usunięty'), 'A': _('Dodany')}[l])); r = Gtk.ListBoxRow(child=b); r.p = p; self.l.append(r)
    def rob(self, a, ok, po=None):
        kat = self.o.folder.get_path()
        def praca():
            try: r = git(kat, *a); e = '' if not r.returncode else (r.stderr or r.stdout).strip()[-600:]
            except (OSError, subprocess.TimeoutExpired) as x: e = str(x)
            na_okno(lambda: (blad(self.o, _('Nie udało się'), e) if e else (self.o.dymek(ok), po and po()), self.o.git_sprawdz()) and False)
        threading.Thread(target=praca, daemon=True).start()
    def zaloz(self):
        if shutil.which('git'): self.rob(['init', '-b', 'main'], _('Utworzono repozytorium')); return
        self.b_zal.set_sensitive(False); self.b_zal.set_label(_('Instaluję…')); w_tle([['mist', 'install', 'git']], lambda ok, l: (self.b_zal.set_sensitive(True), self.o.git_sprawdz(), self.pokaz(None), ok or blad(self.o, _('Nie udało się zainstalować'), l)))
    def zapisz(self):
        t = self.op.get_text().strip()
        if not t: self.op.grab_focus(); return
        kat = self.o.folder.get_path(); kto = [] if git(kat, 'config', 'user.email').stdout.strip() else ['-c', f'user.name={GLib.get_real_name()}', '-c', f'user.email={GLib.get_user_name()}@localhost']
        self.rob(['add', '-A'], '', lambda: self.rob([*kto, 'commit', '-m', t], _('Zapisano wersję'), lambda: self.op.set_text('')))

def pasuje(q, t):
    """Litery q po kolei w t; im blizej siebie i blizej poczatku slowa, tym lepszy wynik (mniejsza liczba)."""
    i, k, ost = 0, 0, -1
    for z in q:
        i = t.find(z, ost + 1)
        if i < 0: return None
        k += i - ost - 1 if ost >= 0 else i * .3; k -= 2 if i == 0 or t[i - 1] in '/_-. ' else 0; ost = i
    return k + len(t) * .02
def paleta(o, tekst=''):
    """Ctrl+P: szybkie otwieranie plikow po kawalku nazwy; ze znakiem > na poczatku (Ctrl+Shift+P) polecenia edytora."""
    d = Adw.Dialog(content_width=600, content_height=430, css_classes=['paleta']); e = Gtk.SearchEntry(placeholder_text=_('Nazwa pliku albo > i polecenie'), margin_top=12, margin_start=12, margin_end=12, margin_bottom=6); l = Gtk.ListBox(css_classes=['navigation-sidebar']); kat = o.folder.get_path() if o.folder else None; pl = [None]
    def wyniki():
        q = e.get_text().strip(); w = []
        if q.startswith('>'): q = q[1:].strip().casefold(); w = [(s, t, sk, 'utilities-terminal-symbolic', f) for t, sk, f in o.polecenia() if (s := pasuje(q, t.casefold())) is not None]
        else:
            if pl[0] is None: pl[0] = [(p, os.path.relpath(p, kat)) for p in pliki_folderu(kat, 8000)] if kat else []
            otw = [k.lokalna for k in o.wszystkie() if k.lokalna]; zr = pl[0] + [(p, ladna(p)) for p in otw + czytaj_ostatnie() if os.path.isfile(p) and not (kat and p.startswith(kat + '/'))]; q = q.casefold()
            for p, r in dict(zr).items():
                n = os.path.basename(p).casefold(); s = pasuje(q, n); s = s if s is not None else (x + 30 if (x := pasuje(q, r.casefold())) is not None else None)
                if s is not None: w.append((s - (5 if p in otw else 0), os.path.basename(p), os.path.dirname(r), ikona_pliku(p), lambda p=p: o.otworz(Gio.File.new_for_path(p))))
        while (r := l.get_row_at_index(0)): l.remove(r)
        for s, t, op, ik, f in sorted(w, key=lambda x: x[0])[:60]: b = Gtk.Box(spacing=10); b.append(Gtk.Image(icon_name=ik, pixel_size=16) if isinstance(ik, str) else Gtk.Image(gicon=ik, pixel_size=18)); b.append(Gtk.Label(label=t, xalign=0)); b.append(Gtk.Label(label=op, xalign=1, hexpand=True, ellipsize=Pango.EllipsizeMode.START, css_classes=['dim-label'])); r = Gtk.ListBoxRow(child=b); r.f = f; l.append(r)
        l.get_row_at_index(0) and l.select_row(l.get_row_at_index(0))
    def wybierz(r): d.force_close(); r and GLib.idle_add(lambda: r.f() and False)
    def klaw(_c, kv, _k, _s):
        if kv not in (Gdk.KEY_Down, Gdk.KEY_Up): return False
        r = l.get_selected_row(); n = l.get_row_at_index((r.get_index() if r else -1) + (1 if kv == Gdk.KEY_Down else -1)); n and (l.select_row(n), n.grab_focus(), e.grab_focus()); return True
    k = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); k.connect('key-pressed', klaw); e.add_controller(k); e.set_search_delay(40); e.connect('search-changed', lambda _e: wyniki()); e.connect('activate', lambda _e: wybierz(l.get_selected_row())); e.connect('stop-search', lambda _e: d.close()); l.connect('row-activated', lambda _l, r: wybierz(r)); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(e); v.append(Gtk.ScrolledWindow(child=l, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); d.set_child(v); e.set_text(tekst); wyniki(); d.present(o); e.grab_focus(); e.set_position(-1)

SZABLONY = (('python', 'Python', 'text/x-python', {'main.py': 'def main():\n    imie = input("Jak masz na imię? ")\n    print(f"Cześć, {imie}!")\n\n\nif __name__ == "__main__":\n    main()\n'}), ('www', 'Strona WWW', 'text/html', {'index.html': '<!doctype html>\n<html lang="pl">\n<head>\n  <meta charset="utf-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1">\n  <title>{n}</title>\n  <link rel="stylesheet" href="styl.css">\n</head>\n<body>\n  <h1>{n}</h1>\n  <button id="b">Kliknij</button>\n  <script src="skrypt.js"></script>\n</body>\n</html>\n', 'styl.css': 'body {\n  font-family: system-ui, sans-serif;\n  max-width: 40rem;\n  margin: 3rem auto;\n  padding: 0 1rem;\n}\n', 'skrypt.js': 'let ile = 0;\ndocument.querySelector("#b").addEventListener("click", (e) => {\n  ile += 1;\n  e.target.textContent = `Kliknięto: ${ile}`;\n});\n'}),
    ('js', 'JavaScript', 'text/javascript', {'index.js': 'console.log("Cześć!");\n'}), ('cpp', 'C++', 'text/x-c++src', {'main.cpp': '#include <iostream>\n\nint main() {\n    std::cout << "Cześć!\\n";\n    return 0;\n}\n'}), ('java', 'Java', 'text/x-java', {'Main.java': 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Cześć!");\n    }\n}\n'}), ('pusty', 'Pusty', 'text/plain', {}))
def nowy_projekt(o):
    """Folder w Dokumenty/Projekty z pierwszym plikiem w wybranym jezyku."""
    n = Adw.EntryRow(title=_('Nazwa')); g = Adw.PreferencesGroup(); g.add(n); w = Adw.ComboRow(title=_('Rodzaj'), model=Gtk.StringList.new([_(x[1]) for x in SZABLONY])); g.add(w); d = Adw.AlertDialog(heading=_('Nowy projekt'), body=_('Powstanie w: {}').format(ladna(projekty())), extra_child=g); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Utwórz')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_response_enabled('tak', False); d.set_default_response('tak'); czysta = lambda: re.sub(r'[/\0]+', '-', n.get_text().strip()).strip('. ')
    def spr(_n): p = czysta(); jest = bool(p) and os.path.exists(os.path.join(projekty(), p)); d.set_response_enabled('tak', bool(p) and not jest); (n.add_css_class if jest else n.remove_css_class)('error')
    def odp(_d, r):
        if r != 'tak' or not czysta(): return
        k = os.path.join(projekty(), czysta()); os.makedirs(k, exist_ok=True); pierwszy = None
        for p, t in SZABLONY[w.get_selected()][3].items():
            with open(os.path.join(k, p), 'w', encoding='utf-8') as f: f.write(t.replace('{n}', czysta()))
            pierwszy = pierwszy or os.path.join(k, p)
        o.ustaw_folder(Gio.File.new_for_path(k)); pierwszy and o.otworz(Gio.File.new_for_path(pierwszy))
    n.connect('changed', spr); n.connect('entry-activated', lambda _x: d.get_response_enabled('tak') and (d.force_close(), odp(None, 'tak'))); d.connect('response', odp); d.present(o); n.grab_focus()
def ekran_startowy(o):
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=26, margin_top=44, margin_bottom=30, margin_start=26, margin_end=26, css_classes=['witaj']); h = Gtk.Box(spacing=16); h.append(Gtk.Image(icon_name='mistos-kod', pixel_size=64)); q = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER); q.append(Gtk.Label(label='MistCode', xalign=0, css_classes=['title-1'])); q.append(Gtk.Label(label=_('Kod zapisuje się w: {}').format(ladna(projekty())), xalign=0, wrap=True, css_classes=['dim-label'])); h.append(q); v.append(h); r = Adw.WrapBox(child_spacing=46, line_spacing=26); v.append(r)
    def kolumna(t, poz):
        k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, width_request=270); k.append(Gtk.Label(label=t, xalign=0, css_classes=['heading'], margin_bottom=6))
        for ik, n, op, f in poz: b = Gtk.Box(spacing=11); b.append(Gtk.Image(icon_name=ik) if isinstance(ik, str) else Gtk.Image(gicon=ik, pixel_size=18)); b.append(Gtk.Label(label=n, xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)); b.append(Gtk.Label(label=op, xalign=1, hexpand=True, ellipsize=Pango.EllipsizeMode.START, max_width_chars=20, css_classes=['dim-label'])); g = Gtk.Button(child=b, css_classes=['flat'], tooltip_text=n); g.connect('clicked', lambda _x, f=f: f()); k.append(g)
        r.append(k)
    A = lambda n: lambda: o.activate_action('win.' + n, None); kolumna(_('Zacznij'), (('document-new-symbolic', _('Nowy plik'), 'Ctrl+N', A('nowy')), ('folder-new-symbolic', _('Nowy projekt'), '', A('projekt')), ('document-open-symbolic', _('Otwórz plik'), 'Ctrl+O', A('otworz')), ('folder-open-symbolic', _('Otwórz folder'), 'Ctrl+Shift+O', A('folder')), ('utilities-terminal-symbolic', _('Wszystkie polecenia'), 'Ctrl+Shift+P', A('polecenia'))))
    ost = czytaj_ostatnie()[:7]; ost and kolumna(_('Ostatnie'), [(Gio.ThemedIcon.new('folder') if os.path.isdir(p) else ikona_pliku(p), os.path.basename(p), krotka(os.path.dirname(p)), lambda p=p: o.otworz(Gio.File.new_for_path(p))) for p in ost])
    return Gtk.ScrolledWindow(child=Adw.Clamp(child=v, maximum_size=760), hscrollbar_policy=Gtk.PolicyType.NEVER)
