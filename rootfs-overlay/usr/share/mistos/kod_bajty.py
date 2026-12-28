"""Pliki binarne w MistCode (.exe, .dll, .so, .class i inne): podglad szesnastkowy, zmiana pojedynczych bajtow, szukanie tekstu i bajtow."""
import mmap, os, re, shutil, struct
import cairo
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, GtkSource, Pango, PangoCairo
import kod_kolory as K
from tlumaczenia import _
from wspolne import blad, Wybor

def binarny(f):
    """Plik z bajtem zero na poczatku to nie tekst; UTF-16 i UTF-32 maja znacznik na starcie."""
    p = f.get_path()
    try:
        with open(p, 'rb') as x: d = x.read(8192)
    except (OSError, TypeError): return False
    return b'\0' in d and not d.startswith((b'\xff\xfe', b'\xfe\xff'))
def opis(d):
    """Krotko, czym jest plik: naglowek PE (Windows), ELF (Linux) albo inny znany."""
    try:
        if d[:2] == b'MZ':
            o = struct.unpack_from('<I', d, 60)[0]
            if d[o:o + 4] != b'PE\0\0': return _('Program DOS')
            ma, fl, mg = struct.unpack_from('<H', d, o + 4)[0], struct.unpack_from('<H', d, o + 22)[0], struct.unpack_from('<H', d, o + 24)[0]; pod = struct.unpack_from('<H', d, o + 24 + 68)[0]; net = struct.unpack_from('<I', d, o + 24 + (208 if mg == 0x10b else 224))[0]
            return ' · '.join(x for x in (_('Biblioteka Windows') if fl & 0x2000 else _('Program Windows'), {0x14c: '32-bit', 0x8664: '64-bit', 0xaa64: 'ARM64'}.get(ma, hex(ma)), '.NET' if net else '', {2: _('okienkowy'), 3: _('konsolowy')}.get(pod, '') if not fl & 0x2000 else '') if x)
        if d[:4] == b'\x7fELF': return ' · '.join((_('Biblioteka Linux') if d[16] == 3 and b'.interp' not in d[:] else _('Program Linux'), '64-bit' if d[4] == 2 else '32-bit'))
    except (struct.error, IndexError): return _('Uszkodzony program')
    for z, n in ((b'\x89PNG', 'PNG'), (b'\xff\xd8\xff', 'JPG'), (b'PK\x03\x04', 'ZIP'), (b'%PDF', 'PDF'), (b'\xca\xfe\xba\xbe', _('Klasa Java')), (b'SQLite format 3', 'SQLite'), (b'\x1f\x8b', 'GZIP'), (b'7z\xbc\xaf', '7z'), (b'OggS', 'OGG'), (b'ID3', 'MP3'), (b'GIF8', 'GIF')):
        if d[:len(z)] == z: return n
    return _('Plik binarny')

class Bajty(Gtk.Box):
    """Karta z bajtami. Dlugosc pliku sie nie zmienia, wiec adresy w programie zostaja na miejscu."""
    def __init__(self, okno, plik):
        super().__init__(orientation=Gtk.Orientation.VERTICAL); self.okno, self.plik = okno, plik; self.buf = GtkSource.Buffer(); self.jez = None; self.bledy = []; self.wczytany = True; self.zm = {}; self.hist = []; self.poz = 0; self.pol = 0; self.tekst = False; self.ost = []; self.czas = 0; self.szuk = GtkSource.SearchContext(buffer=self.buf, settings=GtkSource.SearchSettings())
        with open(plik.get_path(), 'rb') as f: self.d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        self.n = len(self.d); self.sciezka = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.START, css_classes=['sciezka']); self.append(self.sciezka); self.inf = Gtk.Label(label=f'{opis(self.d)} · {GLib.format_size(self.n)}', xalign=0, wrap=True, css_classes=['sciezka']); self.append(self.inf); self.buf.connect('modified-changed', lambda _x: okno.tytuly(self))
        self.pole = p = Gtk.DrawingArea(hexpand=True, vexpand=True, focusable=True, has_tooltip=False); p.set_draw_func(self.rysuj); self.adj = Gtk.Adjustment(lower=0, step_increment=1); self.adj.connect('value-changed', lambda _x: p.queue_draw()); b = Gtk.Box(); b.append(p); b.append(Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.adj)); self.append(b); p.connect('resize', lambda *_x: self.miara())
        k = Gtk.EventControllerKey(); k.connect('key-pressed', self.klawisz); p.add_controller(k); s = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL); s.connect('scroll', lambda _c, _x, dy: (self.adj.set_value(self.adj.get_value() + dy * 3), True)[1]); p.add_controller(s); g = Gtk.GestureClick(); g.connect('pressed', self.klik); p.add_controller(g); f = Gtk.EventControllerFocus(); f.connect('enter', lambda _x: p.queue_draw()); f.connect('leave', lambda _x: p.queue_draw()); p.add_controller(f); self.odswiez()
    nazwa = property(lambda s: s.plik.get_basename()); lokalna = property(lambda s: s.plik.get_path())
    def bajt(self, i): return self.zm.get(i, self.d[i])
    # ------------------------------------------------ rysowanie
    def odswiez(self): self.k = K.kolory(); self.czc = Pango.FontDescription(f"Monospace {K.czytaj('czcionka', 13)}"); self.miara(); self.pole.queue_draw()
    def miara(self):
        l = self.pole.create_pango_layout('0' * 20); l.set_font_description(self.czc); w, h = l.get_size(); h = -(-h // Pango.SCALE); self.zn = w / 20 / Pango.SCALE; self.wy = h + 4; self.ile = max(1, self.pole.get_height() // self.wy); m = self.pole.get_width() / self.zn - 12; self.kol = 16 if m >= 16 * 4 + 3 else 8 if m >= 8 * 4 + 3 else 4; self.adj.configure(min(self.adj.get_value(), max(0, self.wierszy() - self.ile)), 0, max(self.ile, self.wierszy() + 1), 1, self.ile, self.ile)
    def wierszy(self): return (self.n + self.kol - 1) // self.kol
    def x_hex(self, c): return (11 + c * 3 + (c >= self.kol // 2)) * self.zn
    def x_txt(self, c): return (11 + self.kol * 3 + 3 + c) * self.zn
    def rysuj(self, _a, c, W, H):
        P = lambda h, a=1: (lambda r: c.set_source_rgba(r.red, r.green, r.blue, a))((lambda r: (r.parse(h), r)[1])(Gdk.RGBA())); k = self.k; l = self.pole.create_pango_layout(''); l.set_font_description(self.czc); w0 = int(self.adj.get_value()); fok = self.pole.has_focus()
        for w in range(self.ile + 1):
            o = (w0 + w) * self.kol; y = w * self.wy
            if o >= self.n: break
            if o <= self.poz < o + self.kol: P(k['tekst'], .05); c.rectangle(0, y, W, self.wy); c.fill()
            c.move_to(self.zn, y + 2); P(k['komentarz']); l.set_text(f'{o:08X}', -1); PangoCairo.show_layout(c, l); grupy = {}
            for i in range(min(self.kol, self.n - o)):
                b = self.bajt(o + i); wid = 32 <= b < 127; kol = '#f0a13a' if o + i in self.zm else k['napis'] if wid else k['komentarz'] if b == 0 else k['liczba']
                if o + i == self.poz:
                    for tx, x, sz in ((False, self.x_hex(i), 2), (True, self.x_txt(i), 1)): P(k['typ'], .55 if tx == self.tekst and fok else .22); c.rectangle(x - 1, y + 1, sz * self.zn + 2, self.wy - 2); c.fill()
                    if fok and not self.tekst: P(k['tekst']); c.rectangle(self.x_hex(i) + self.pol * self.zn, y + self.wy - 4, self.zn, 2); c.fill()
                grupy.setdefault(kol, []).append((i, b, wid))
            for kol, g in grupy.items():   # jeden kolor to jeden napis, wiec cale okno rysuje sie szybko
                P(kol); t = [' '] * (self.kol * 3 + 4 + self.kol)
                for i, b, wid in g: x = i * 3 + (i >= self.kol // 2); t[x:x + 2] = f'{b:02X}'; t[self.kol * 3 + 3 + i] = chr(b) if wid else '·'
                c.move_to(11 * self.zn, y + 2); l.set_text(''.join(t), -1); PangoCairo.show_layout(c, l)
    # ------------------------------------------------ mysz i klawisze
    def klik(self, _g, _n, x, y):
        self.pole.grab_focus(); o = (int(self.adj.get_value()) + int(y // self.wy)) * self.kol; z = x / self.zn; self.tekst = z >= 11 + self.kol * 3 + 2; c = int(z - 11 - self.kol * 3 - 3) if self.tekst else next((i for i in reversed(range(self.kol)) if x >= self.x_hex(i) - self.zn / 2), 0); self.idz_do(o + max(0, min(self.kol - 1, c)))
    def idz_do(self, i):
        self.poz = max(0, min(self.n - 1, i)); self.pol = 0; w = self.poz // self.kol; v = int(self.adj.get_value()); (w < v and self.adj.set_value(w)) or (w >= v + self.ile and self.adj.set_value(w - self.ile + 1)); self.pole.queue_draw(); self.okno.stan(self)
    def ustaw(self, i, b):
        self.hist.append((i, self.zm.get(i))); self.zm[i] = b
        if b == self.d[i]: del self.zm[i]
        self.buf.set_modified(bool(self.zm)); self.pole.queue_draw()
    def klawisz(self, _c, k, _s, st):
        n = Gdk.keyval_name(k); r = {'Left': -1, 'Right': 1, 'Up': -self.kol, 'Down': self.kol, 'Page_Up': -self.ile * self.kol, 'Page_Down': self.ile * self.kol}.get(n)
        if st & Gdk.ModifierType.CONTROL_MASK:
            if n == 'z' and self.hist: i, b = self.hist.pop(); self.zm.pop(i, None) if b is None else self.zm.__setitem__(i, b); self.buf.set_modified(bool(self.zm)); self.idz_do(i); return True
            if n in ('Home', 'End'): self.idz_do(0 if n == 'Home' else self.n - 1); return True
            return False
        if r: self.idz_do(self.poz + r); return True
        if n in ('Home', 'End'): self.idz_do(self.poz // self.kol * self.kol + (0 if n == 'Home' else self.kol - 1)); return True
        if n == 'Tab': self.tekst = not self.tekst; self.pol = 0; self.pole.queue_draw(); return True
        if n == 'F3': self.nastepny(); return True
        u = Gdk.keyval_to_unicode(k); z = chr(u) if u else ''
        if not z or not z.isprintable() or st & Gdk.ModifierType.ALT_MASK: return False
        if self.tekst:
            if ord(z) < 127: self.ustaw(self.poz, ord(z)); self.idz_do(self.poz + 1)
            return True
        if z not in '0123456789abcdefABCDEF': return True
        v, b = int(z, 16), self.bajt(self.poz)
        if self.pol == 0: self.ustaw(self.poz, v << 4 | b & 15); self.pol = 1; self.pole.queue_draw()
        else: self.ustaw(self.poz, b & 240 | v); self.idz_do(self.poz + 1)
        return True
    # ------------------------------------------------ szukanie, zapis
    def okienko(self, tyt, opis_, pole, po, tak):
        e = Adw.EntryRow(title=pole); g = Adw.PreferencesGroup(); g.add(e); d = Adw.AlertDialog(heading=tyt, body=opis_, extra_child=g); d.add_response('nie', _('Anuluj')); d.add_response('tak', tak); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_default_response('tak'); e.connect('entry-activated', lambda _x: (d.close(), po(e.get_text()))); d.connect('response', lambda _d, r: r == 'tak' and po(e.get_text())); d.present(self.okno); e.grab_focus()
    def szukaj_okno(self): self.okienko(_('Szukaj'), _('Wpisz tekst albo bajty, na przykład 4D 5A 90. Następne miejsce: F3.'), _('Tekst albo bajty'), self.szukaj, _('Szukaj'))
    def do_miejsca(self): self.okienko(_('Idź do adresu'), _('Adres szesnastkowo, na przykład 1F40.'), _('Adres'), lambda t: re.fullmatch(r'\s*(0x)?[0-9a-fA-F]+\s*', t) and self.idz_do(int(t, 16)), _('Idź'))
    def szukaj(self, t):
        if not t: return
        b = bytes.fromhex(t) if re.fullmatch(r'([0-9a-fA-F]{2}\s+)+[0-9a-fA-F]{2}\s*', t) else t.encode(); self.ost = [b] if b != t.encode() else [b, t.encode('utf-16-le')]; self.nastepny()   # Windows trzyma teksty takze jako UTF-16
    def nastepny(self):
        if not self.ost: self.szukaj_okno(); return
        for od in (self.poz + 1, 0):
            m = [i for i in (self.d.find(b, od) for b in self.ost) if i >= 0]
            if m: self.idz_do(min(m)); return
        self.okno.dymki.add_toast(Adw.Toast(title=_('Nie znaleziono'), timeout=2))
    def zapisz(self, po=None, jako=None):
        """Zapisuje tylko zmienione bajty. Przy pierwszym zapisie zostawia obok kopie oryginalu."""
        p = jako.get_path() if jako else self.lokalna
        try:
            if jako: shutil.copy2(self.lokalna, p)
            elif self.zm and not os.path.exists(p + '.oryginal'): shutil.copy2(p, p + '.oryginal'); self.okno.dymki.add_toast(Adw.Toast(title=_('Kopia oryginału: {}').format(self.nazwa + '.oryginal')))
            n = p + '.nowe'; shutil.copy2(p, n)   # program moze byc wlasnie uruchomiony, wiec podmiana calego pliku
            with open(n, 'r+b') as f:
                for i, b in self.zm.items(): f.seek(i); f.write(bytes([b]))
            os.replace(n, p); self.plik = jako or self.plik
            with open(p, 'rb') as f: self.d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        except OSError as e: blad(self.okno, _('Nie udało się zapisać {}').format(self.nazwa), str(e)); return
        self.zm, self.hist = {}, []; self.buf.set_modified(False); self.okno.tytuly(self); self.pole.queue_draw(); po and po()
    def zapisz_jako(self, po=None):
        def koniec(d, r):
            try: self.zapisz(po, d.save_finish(r))
            except GLib.Error: pass   # anulowano
        Wybor(title=_('Zapisz jako'), initial_name=self.nazwa).save(self.okno, None, koniec)
    def opis_stanu(self): b = self.bajt(self.poz); return _('Adres {}, bajt {}').format(f'{self.poz:X}', f'{b:02X} = {b}')
    def idz(self, *_x): pass
    def komentarz(self): pass
