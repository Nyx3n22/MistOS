"""Mapa pliku z boku MistCode. Rysowana raz do pamieci i odswiezana dopiero po przerwie w pisaniu: mapa z GtkSourceView malowala sie od nowa przy kazdej literze."""
import re
import cairo
from gi.repository import Gdk, GLib, Gtk
import kod_kolory as K
import kod_slowa as S

SZER, W, ZAPAS = 96, 2, 240   # szerokosc, wysokosc wiersza w pikselach, wiersze narysowane na zapas
KOMENTARZ = {'python3': '#', 'sh': '#', 'ruby': '#', 'yaml': '#', 'perl': '#', 'r': '#', 'makefile': '#', 'ini': '[#;]', 'toml': '#', 'gdscript': '#', 'docker': '#', 'lua': '--', 'luau': '--', 'sql': '--', 'haskell': '--', 'html': '', 'xml': '', 'css': '', 'markdown': '', 'json': ''}
BLOK = {'python3': ('"""', '"""'), 'gdscript': ('"""', '"""'), 'html': ('<!--', '-->'), 'xml': ('<!--', '-->'), 'vue': ('<!--', '-->'), 'svelte': ('<!--', '-->'), 'lua': ('--[[', ']]'), 'luau': ('--[[', ']]')}
class Mapa(Gtk.DrawingArea):
    def __init__(self, karta):
        super().__init__(width_request=SZER, vexpand=True); self.k = karta; self.obr = None; self.od = self.ile = self.razem = 0; self.pam = {}; self.stare = True; self.t = 0; self.jez = None; self.set_draw_func(self.rysuj)
        karta.buf.connect('changed', lambda _b: self.pozniej()); a = karta.sc.get_vadjustment(); a.connect('value-changed', lambda _a: self.queue_draw()); a.connect('changed', lambda _a: self.queue_draw())
        g = Gtk.GestureDrag(); g.connect('drag-begin', lambda g, _x, y: self.idz(y)); g.connect('drag-update', lambda g, _x, y: self.idz(g.get_start_point()[2] + y)); self.add_controller(g); self.connect('destroy', lambda _x: self.t and GLib.source_remove(self.t))
    def pozniej(self, ms=420):
        if self.t: GLib.source_remove(self.t)
        self.t = GLib.timeout_add(ms, self.teraz)
    def teraz(self): self.t = 0; self.stare = True; self.queue_draw(); return False
    def nowe_kolory(self): self.pam = {}; self.stare = True; self.queue_draw()
    def okno(self):
        """(pierwszy widoczny wiersz, ile widac, pierwszy wiersz mapy) z polozenia przewijania; wiersze maja rowna wysokosc."""
        a = self.k.sc.get_vadjustment(); n = max(1, self.k.buf.get_line_count()); h = max(1, self.wiersz()); w0 = a.get_value() / h; ile = a.get_page_size() / h; p = self.k.pole
        if p.get_wrap_mode() != Gtk.WrapMode.NONE: r = p.get_visible_rect(); w0 = p.get_line_at_y(r.y)[0].get_line(); ile = p.get_line_at_y(r.y + r.height)[0].get_line() - w0 + 1   # zawijane wiersze maja rozna wysokosc
        mam = self.get_height() / W; zakres = max(1e-6, a.get_upper() - a.get_page_size())
        return w0, ile, max(0, n - mam) * min(1, a.get_value() / zakres) if n > mam else 0
    def wiersz(self): p = self.k.pole; r = p.get_iter_location(self.k.buf.get_start_iter()); return r.height + p.get_pixels_above_lines() + p.get_pixels_below_lines()
    def idz(self, y):
        a = self.k.sc.get_vadjustment(); _w, ile, m0 = self.okno(); n = max(0, m0 + y / W - ile / 2)
        if self.k.pole.get_wrap_mode() == Gtk.WrapMode.NONE: a.set_value(n * self.wiersz())
        else: b = self.k.buf; a.set_value(self.k.pole.get_line_yrange(b.get_iter_at_line(min(int(n), b.get_line_count() - 1))[1])[0])
    def czesci(self, l, blok):
        """Kawalki wiersza: [(poczatek, dlugosc, kolor)] i stan komentarza wielowierszowego na koncu."""
        m = self.pam.get((l, blok))
        if m is not None: return m
        w, x = [], l.expandtabs(4)[:400]; o, z = BLOK.get(self.jez, ('/*', '*/')); i = 0; rola = 'napis' if o == '"""' else 'komentarz'
        def dodaj(a, b, r): a < SZER - 6 and b > a and w.append((a, min(b, SZER - 6) - a, r))
        while i < len(x):
            if blok:
                e = x.find(z, i); k = len(x) if e < 0 else e + len(z); dodaj(i + len(x[i:k]) - len(x[i:k].lstrip()), k, rola); i = k; blok = e < 0; continue
            t = self.wzor.search(x, i)
            if not t: break
            r = t.lastgroup
            if r == 'blok': blok = True; dodaj(t.start(), t.end(), rola); i = t.end(); continue
            dodaj(t.start(), t.end(), {'kom': 'komentarz', 'nap': 'napis', 'licz': 'liczba', 'fun': 'funkcja', 'naw': 'nawias'}.get(r) or ('slowo' if t[0] in self.slowa else 'tekst')); i = t.end()
        self.pam[(l, blok)] = m = (w, blok) if len(self.pam) < 60000 else (self.pam.clear(), (w, blok))[1]; return m
    def buduj(self, m0):
        j = self.k.jez
        if j != self.jez or not hasattr(self, 'wzor'):
            self.jez = j; self.pam = {}; self.slowa = set(S.SLOWA.get(j, '').split()) if j != 'python3' else set(__import__('keyword').kwlist); kom = KOMENTARZ.get(j, '//') if j else ''
            self.wzor = re.compile((rf'(?P<blok>{re.escape(BLOK.get(j, ("/*",))[0])})|' if j else '') + (f'(?P<kom>{kom}.*)|' if kom else '') + r'''(?P<nap>"(?:\\.|[^"\\])*"?|'(?:\\.|[^'\\])*'?|`[^`]*`?)|(?P<fun>[A-Za-z_]\w*(?=\())|(?P<sl>[^\W\d]\w*)|(?P<licz>\d[\w.]*)|(?P<naw>[()\[\]{}]+)|(?P<inne>[^\s\w"'`()\[\]{}]+?(?=[\s\w"'`()\[\]{}/#-]|$))''')
        b = self.k.buf; L = b.get_text(b.get_start_iter(), b.get_end_iter(), False).split('\n') if b.get_char_count() < 2_000_000 else []; self.razem = len(L); a = max(0, int(m0) - ZAPAS); e = min(len(L), int(m0 + self.get_height() / W) + ZAPAS); self.od, self.ile = a, e - a; blok = False; zb = {}
        for n in range(e):
            w, blok = self.czesci(L[n], blok)
            if n >= a: [zb.setdefault(r, []).append((x + 4, (n - a) * W, d)) for x, d, r in w]
        self.obr = cairo.ImageSurface(cairo.FORMAT_ARGB32, SZER, max(1, self.ile * W)); c = cairo.Context(self.obr); c.set_antialias(cairo.ANTIALIAS_NONE); kol = K.kolory()
        for r, p in zb.items():
            q = Gdk.RGBA(); q.parse(kol.get(r, kol['tekst'])); c.set_source_rgba(q.red, q.green, q.blue, .8 if r != 'tekst' else .55); [c.rectangle(x, y, d, W - .5 if W > 2 else 1.4) for x, y, d in p]; c.fill()
        t = Gdk.RGBA(); t.parse(kol['tekst']); self.okienko = (t.red, t.green, t.blue); self.stare = False
    def rysuj(self, _d, c, w, h):
        w0, ile, m0 = self.okno()
        if self.stare or self.obr is None or m0 < self.od and self.od or m0 + h / W > self.od + self.ile and self.od + self.ile < self.razem: self.buduj(m0)
        c.set_source_surface(self.obr, 0, (self.od - m0) * W); c.paint()
        if ile >= self.razem: return   # caly plik widac bez przewijania: ramka nic nie mowi
        c.set_source_rgba(*self.okienko, .11); c.rectangle(0, (w0 - m0) * W, w, max(8, ile * W)); c.fill()
