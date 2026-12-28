"""MistFoto: przegladanie i edycja zdjec. Obliczenia sa w foto_obraz.py; tu okno, plotno i narzedzia."""
import math, os, re, subprocess, sys, threading
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); gi.require_version('PangoCairo', '1.0')
import cairo
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango, PangoCairo
import foto_obraz as F
import profil
import styl
import ustawienia as U
from tlumaczenia import _
from wspolne import SLABY, blad, na_okno, Wybor

STYL = '''
.foto .plotno { background: #ececef; } .foto.ciemne .plotno { background: #17171a; } .foto .pasek-foto { background: alpha(var(--window-bg-color), .92); border-radius: 99px; padding: 4px 8px; margin: 12px; border: 1px solid alpha(currentColor, .10); }
.foto .bok { background: var(--sidebar-bg-color); } .foto .bok scale { padding: 0 2px; } .foto .kor-nazwa { font-weight: 500; font-size: 14px; } .foto entry.kor-ile { font-size: 13.5px; font-feature-settings: 'tnum'; min-height: 26px; padding: 0 7px; border-radius: 8px; background: transparent; box-shadow: none; } .foto entry.kor-ile:hover { background: alpha(currentColor, .07); } .foto entry.kor-ile:focus-within { background: alpha(currentColor, .09); outline: 2px solid var(--accent-bg-color); outline-offset: -2px; } .foto .suwak-foto { margin-bottom: 4px; }
.foto button.filtr { padding: 4px 4px 7px; border-radius: 13px; background: transparent; font-weight: 500; font-size: 12.5px; } .foto button.filtr:checked { box-shadow: 0 0 0 2px var(--accent-bg-color); } .foto button.filtr picture { border-radius: 10px; }
.foto button.narz { min-width: 40px; min-height: 40px; padding: 0; border-radius: 12px; } .foto button.narz:checked { background: var(--accent-bg-color); color: var(--accent-fg-color); }
.foto button.farba { min-width: 28px; min-height: 28px; padding: 0; border-radius: 99px; box-shadow: inset 0 0 0 1px alpha(currentColor, .22); } .foto button.farba:checked { box-shadow: 0 0 0 2px var(--window-bg-color), 0 0 0 4px var(--window-fg-color); }
'''
FARBY = ['#ff3b30', '#ff9500', '#ffd60a', '#34c759', '#0a84ff', '#af52de', '#ff2d92', '#ffffff', '#1d1d1f']
STYL += ''.join(f'.foto button.farba-{i} {{ background: {k}; }}\n' for i, k in enumerate(FARBY))
NAZWY = [('jasnosc', 'Jasność'), ('kontrast', 'Kontrast'), ('swiatla', 'Światła'), ('cienie', 'Cienie'), ('nasycenie', 'Nasycenie'), ('cieplo', 'Ciepło'), ('ostrosc', 'Ostrość'), ('winieta', 'Winieta')]
NARZ = [('pioro', 'document-edit-symbolic', 'Pióro'), ('zakreslacz', 'mistos-zakreslacz-symbolic', 'Zakreślacz'), ('strzalka', 'mistos-strzalka-symbolic', 'Strzałka'), ('prostokat', 'checkbox-symbolic', 'Prostokąt'), ('elipsa', 'radio-symbolic', 'Elipsa'), ('tekst', 'insert-text-symbolic', 'Tekst'), ('zamaz', 'view-conceal-symbolic', 'Zamaż')]
PROPORCJE = [('Dowolne', None), ('Jak zdjęcie', 0), ('1:1', 1), ('4:3', 4 / 3), ('3:2', 1.5), ('16:9', 16 / 9), ('9:16', 9 / 16)]
MALY = 1300 if SLABY else 2200

def powierzchnia(i):
    """Obraz Pillow -> powierzchnia cairo (premultiplikowane BGRA)."""
    i = i.convert('RGBA').convert('RGBa') if i.mode == 'RGBA' else i.convert('RGBA'); d = bytearray(i.tobytes('raw', 'BGRa' if i.mode == 'RGBa' else 'BGRA')); return cairo.ImageSurface.create_for_data(d, cairo.FORMAT_ARGB32, i.size[0], i.size[1], i.size[0] * 4)
def tekstura(i): i = i.convert('RGB'); return Gdk.MemoryTexture.new(i.size[0], i.size[1], Gdk.MemoryFormat.R8G8B8, GLib.Bytes.new(i.tobytes()), i.size[0] * 3)

def rysuj_warstwe(c, n, x, y, W):
    """Rysunek wprost na ekranie, w jego rozdzielczosci: tak samo wyglada w trakcie rysowania, po puszczeniu przycisku i w zapisanym pliku."""
    P = [(x + a * W, y + b * W) for a, b in n['pkt']]; g = max(1, n.get('gr', .006) * W); k = Gdk.RGBA(); k.parse(n.get('kolor', '#888888')); c.set_source_rgb(k.red, k.green, k.blue); c.set_line_width(g); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.new_path(); (x0, y0), (x1, y1) = P[0], P[-1]
    if n['typ'] in ('pioro', 'zakreslacz'):
        zak = n['typ'] == 'zakreslacz'; zak and c.push_group(); c.move_to(*P[0])
        for a, b in zip(P[1:], P[2:]): m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); q = c.get_current_point(); c.curve_to(q[0] + (a[0] - q[0]) * 2 / 3, q[1] + (a[1] - q[1]) * 2 / 3, m[0] + (a[0] - m[0]) * 2 / 3, m[1] + (a[1] - m[1]) * 2 / 3, *m)
        c.line_to(*P[-1]); c.stroke()
        if zak: c.pop_group_to_source(); c.paint_with_alpha(.4)
    elif n['typ'] == 'elipsa':
        if abs(x1 - x0) > g and abs(y1 - y0) > g: c.save(); c.translate((x0 + x1) / 2, (y0 + y1) / 2); c.scale((abs(x1 - x0) - g) / 2, (abs(y1 - y0) - g) / 2); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore(); c.stroke()
    elif n['typ'] == 'prostokat':
        l, t, s, h = min(x0, x1) + g / 2, min(y0, y1) + g / 2, max(1, abs(x1 - x0) - g), max(1, abs(y1 - y0) - g); r = min(g * .9, s / 2, h / 2)
        for a, b, o in ((l + s - r, t + r, -.5), (l + s - r, t + h - r, 0), (l + r, t + h - r, .5), (l + r, t + r, 1)): c.arc(a, b, r, o * math.pi, (o + .5) * math.pi)
        c.close_path(); c.stroke()
    elif n['typ'] == 'zamaz': c.set_source_rgba(.5, .5, .5, .35); c.rectangle(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)); c.fill_preserve(); c.set_source_rgb(.5, .5, .5); c.set_line_width(1.5); c.stroke()
    elif n['typ'] == 'tekst':
        l = PangoCairo.create_layout(c); f = Pango.FontDescription('Adwaita Sans Bold'); px = max(6, n['gr'] * W); f.set_absolute_size(px * Pango.SCALE); l.set_font_description(f); l.set_alignment(Pango.Alignment.CENTER); l.set_text(n['tekst'], -1); s, h = l.get_pixel_size(); c.move_to(x0 - s / 2, y0 - h / 2); PangoCairo.layout_path(c, l)
        if n.get('obrys'): c.save(); jasny = min(k.red, k.green, k.blue) > .5 or k.red + k.green + k.blue > 2; c.set_source_rgb(*(0, 0, 0) if jasny else (1, 1, 1)); c.set_line_width(max(2, px / 8)); c.stroke_preserve(); c.restore()
        c.fill()
    else:
        a = math.atan2(y1 - y0, x1 - x0); L = g * 4.2; c.move_to(x0, y0); c.line_to(x1 - math.cos(a) * L * .7, y1 - math.sin(a) * L * .7); c.stroke(); c.move_to(x1, y1); [c.line_to(x1 - math.cos(a + o) * L, y1 - math.sin(a + o) * L) for o in (.46, -.46)]; c.close_path(); c.fill()

class Suwak(Gtk.Box):
    """Suwak korekty: nazwa i liczba nad torem, wypelnienie od zera. Liczbe mozna wpisac; dwuklik w tor wraca do zera."""
    def __init__(self, nazwa, od, do, krok, zmiana, znak=True, jedn='', zero=0):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2, css_classes=['suwak-foto']); self.od, self.do, self.krok, self.zmiana, self.znak, self.jedn, self.zero, self.v = od, do, krok, zmiana, znak, jedn, zero, zero
        h = Gtk.Box(); h.append(Gtk.Label(label=nazwa, xalign=0, hexpand=True, css_classes=['kor-nazwa'])); self.pole = Gtk.Entry(width_chars=6, max_width_chars=6, xalign=1, valign=Gtk.Align.CENTER, css_classes=['kor-ile'], tooltip_text=_('Kliknij, żeby wpisać liczbę')); h.append(self.pole); self.append(h)
        self.pole.connect('activate', lambda _e: self.wpisane()); f = Gtk.EventControllerFocus(); f.connect('leave', lambda _c: self.wpisane()); f.connect('enter', lambda _c: GLib.idle_add(lambda: self.pole.select_region(0, -1) and False)); self.pole.add_controller(f)
        def klaw(_c, kv, _k, _s):
            d = {Gdk.KEY_Up: 1, Gdk.KEY_Down: -1, Gdk.KEY_Page_Up: 10, Gdk.KEY_Page_Down: -10}.get(kv)
            if d: self.ustaw(self.v + d * self.krok, True)
            return bool(d)
        k = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); k.connect('key-pressed', klaw); self.pole.add_controller(k)
        self.tor = Gtk.DrawingArea(content_height=26, hexpand=True, focusable=True, cursor=Gdk.Cursor.new_from_name('pointer')); self.tor.set_draw_func(self.rysuj); self.append(self.tor); self.nad = self.ciagnie = False
        d = Gtk.GestureDrag(); d.connect('drag-begin', self.poczatek); d.connect('drag-update', lambda _g, dx, _dy: self.z_myszy(self.x0 + dx)); d.connect('drag-end', lambda *_x: (setattr(self, 'ciagnie', False), self.tor.queue_draw())); self.tor.add_controller(d)
        p = Gtk.GestureClick(); p.connect('pressed', lambda _g, n, _x, _y: n == 2 and self.ustaw(self.zero, True)); self.tor.add_controller(p); m = Gtk.EventControllerMotion(); m.connect('enter', lambda *_x: (setattr(self, 'nad', True), self.tor.queue_draw())); m.connect('leave', lambda *_x: (setattr(self, 'nad', False), self.tor.queue_draw())); self.tor.add_controller(m)
        def strz(_c, kv, _k, _s):
            d = {Gdk.KEY_Right: 1, Gdk.KEY_Left: -1, Gdk.KEY_Page_Up: 10, Gdk.KEY_Page_Down: -10}.get(kv); d and self.ustaw(self.v + d * self.krok, True); kv == Gdk.KEY_Home and self.ustaw(self.zero, True); return bool(d) or kv == Gdk.KEY_Home
        k = Gtk.EventControllerKey(); k.connect('key-pressed', strz); self.tor.add_controller(k); self.pokaz()
    R = 9
    def poczatek(self, _g, x, _y): self.tor.grab_focus(); self.ciagnie = True; self.x0 = x; self.z_myszy(x)
    def z_myszy(self, x):
        s = max(1, self.tor.get_width() - 2 * self.R); v = self.od + (min(1, max(0, (x - self.R) / s))) * (self.do - self.od)
        if abs(v - self.zero) < (self.do - self.od) * .018: v = self.zero   # lekko przyciaga do zera
        self.ustaw(v, True)
    def napis(self): v = f'{self.v:.1f}'.rstrip('0').rstrip('.') if self.krok < 1 else str(round(self.v)); return ('+' if self.znak and self.v > 0 else '') + v.replace('.', ',') + self.jedn
    def pokaz(self): self.pole.set_text(self.napis()); self.tor.queue_draw()
    def ustaw(self, v, od_reki=False):
        v = max(self.od, min(self.do, round(v / self.krok) * self.krok))
        if v == self.v: self.pokaz(); return
        self.v = v; self.pokaz(); od_reki and self.zmiana(v)
    def wpisane(self):
        try: self.ustaw(float(re.sub(r'[^0-9,.+-]', '', self.pole.get_text()).replace(',', '.')), True)
        except ValueError: self.pokaz()
    def rysuj(self, _a, c, w, h):
        k = self.tor.get_color(); a = Adw.StyleManager.get_default().get_accent_color_rgba() if U.obecny_akcent() != 'mono' else k; R = self.R; X = lambda v: R + (v - self.od) / (self.do - self.od) * (w - 2 * R); y = h / 2; c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(4)
        c.set_source_rgba(k.red, k.green, k.blue, .14); c.move_to(R, y); c.line_to(w - R, y); c.stroke(); x, z = X(self.v), X(self.zero)
        if self.od < self.zero < self.do: c.set_source_rgba(k.red, k.green, k.blue, .3); c.arc(z, y, 3, 0, 2 * math.pi); c.fill()
        if abs(x - z) > 1: c.set_source_rgba(a.red, a.green, a.blue, 1); c.move_to(z, y); c.line_to(x, y); c.stroke()
        r = R if self.nad or self.ciagnie else R - 1.5; c.set_source_rgba(0, 0, 0, .16); c.arc(x, y + 1, r + .8, 0, 2 * math.pi); c.fill(); c.set_source_rgb(1, 1, 1); c.arc(x, y, r, 0, 2 * math.pi); c.fill_preserve(); c.set_source_rgba(0, 0, 0, .22); c.set_line_width(1); c.stroke()
        if self.tor.has_visible_focus(): c.set_source_rgba(a.red, a.green, a.blue, .5); c.set_line_width(2); c.arc(x, y, r + 2.5, 0, 2 * math.pi); c.stroke()

class Plotno(Gtk.DrawingArea):
    """Zdjecie na srodku: kolko powieksza, przeciaganie przesuwa; w edycji takze kadr i rysowanie."""
    def __init__(self, okno):
        super().__init__(hexpand=True, vexpand=True, focusable=True); self.add_css_class('plotno'); self.o = okno; self.pow = None; self.rozm = (1, 1); self.zoom = None; self.px = self.py = 0.0; self.tryb = 'widok'; self.kadr = [0, 0, 1, 1]; self.prop = None; self.nowa = None; self.wektory = []; self.chwyt = None; self.mysz = (0, 0); self.stary = None; self.wej = 1.0; self.ruchy = None; self.set_draw_func(self.rysuj); self.connect('resize', lambda *_x: self.pow and self.o.po_zoomie())
        k = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL); k.connect('scroll', self.kolko); self.add_controller(k); d = Gtk.GestureDrag(); d.connect('drag-begin', self.start); d.connect('drag-update', self.ruch); d.connect('drag-end', self.koniec); self.add_controller(d); m = Gtk.EventControllerMotion(); m.connect('motion', self.nad); self.add_controller(m)
        z = Gtk.GestureZoom(); z.connect('begin', lambda *_x: setattr(self, 'z0', self.skala())); z.connect('scale-changed', lambda _g, s: self.powieksz(self.z0 * s)); self.add_controller(z); p = Gtk.GestureClick(); p.connect('pressed', lambda _g, n, x, y: n == 2 and self.tryb == 'widok' and self.powieksz(None if self.zoom else 1.0, x, y)); self.add_controller(p)
    def ustaw(self, i, pelny=None, plynnie=False):
        """plynnie: nowe zdjecie wylania sie z poprzedniego albo, gdy to pierwsze, lekko podplywa."""
        if plynnie and self.get_mapped() and self.get_settings().get_property('gtk-enable-animations'):
            self.stary = (self.pow, self.ramka()) if self.pow else None; self.wej = 0.0; self.ruchy and self.ruchy.skip(); a = self.ruchy = Adw.TimedAnimation(widget=self, value_from=0, value_to=1, duration=190 if self.stary else 260, easing=Adw.Easing.EASE_OUT_CUBIC, target=Adw.CallbackAnimationTarget.new(self.klatka)); a.connect('done', lambda _a: (setattr(self, 'stary', None), setattr(self, 'wej', 1.0), self.queue_draw())); self.pow = powierzchnia(i); self.rozm = pelny or i.size; a.play(); return
        self.pow = powierzchnia(i); self.rozm = pelny or i.size; self.queue_draw()
    def klatka(self, v): self.wej = v; self.queue_draw()
    def skala(self):
        """Ile punktow ekranu przypada na punkt zdjecia w pelnym rozmiarze."""
        w, h = self.get_width(), self.get_height(); m = 46 if self.tryb == 'kadr' else 12; d = min((w - 2 * m) / self.rozm[0], (h - 2 * m) / self.rozm[1]); return self.zoom or min(d, 1.0 if max(self.rozm) > 400 else 3.0)
    def ramka(self): s = self.skala(); w, h = self.rozm[0] * s, self.rozm[1] * s; return (self.get_width() - w) / 2 + self.px, (self.get_height() - h) / 2 + self.py, w, h
    def powieksz(self, s, x=None, y=None):
        W, H = self.get_width(), self.get_height(); x, y = (W / 2, H / 2) if x is None else (x, y); a = self.ramka()
        if s is None: self.zoom = None; self.px = self.py = 0
        else: self.zoom = max(.02, min(24, s)); n = self.rozm[0] * self.zoom, self.rozm[1] * self.zoom; self.px = x - (x - a[0]) / a[2] * n[0] - (W - n[0]) / 2; self.py = y - (y - a[1]) / a[3] * n[1] - (H - n[1]) / 2; self.granice()
        self.queue_draw(); self.o.po_zoomie()
    def granice(self): s = self.skala(); [setattr(self, n, max(-g, min(g, getattr(self, n)))) for n, g in (('px', max(0, (self.rozm[0] * s - self.get_width()) / 2 + 40)), ('py', max(0, (self.rozm[1] * s - self.get_height()) / 2 + 40)))]
    def kolko(self, _c, _dx, dy): self.powieksz(self.skala() * (1 / 1.15 if dy > 0 else 1.15), *self.mysz); return True
    def rysuj(self, _a, c, W, H):
        if not self.pow: return
        x, y, w, h = self.ramka()
        if self.wej < 1:   # przejscie miedzy zdjeciami
            if self.stary: s, r = self.stary; c.save(); c.translate(r[0], r[1]); c.scale(r[2] / s.get_width(), r[3] / s.get_height()); c.set_source_surface(s, 0, 0); c.get_source().set_filter(cairo.FILTER_BILINEAR); c.paint_with_alpha(1 - self.wej); c.restore()
            k = 1 if self.stary else .955 + .045 * self.wej; c.save(); c.translate(x + w * (1 - k) / 2, y + h * (1 - k) / 2); c.scale(w * k / self.pow.get_width(), h * k / self.pow.get_height()); c.set_source_surface(self.pow, 0, 0); c.get_source().set_filter(cairo.FILTER_BILINEAR); c.paint_with_alpha(self.wej); c.restore(); return
        c.save(); c.rectangle(x, y, w, h); c.clip()
        if self.o.przezroczyste:   # szachownica pod przezroczystoscia
            c.set_source_rgb(.82, .82, .84); c.paint(); c.set_source_rgb(.94, .94, .95)
            for a in range(int(w // 12) + 1):
                for b in range(int(h // 12) + 1): (a + b) % 2 or c.rectangle(x + a * 12, y + b * 12, 12, 12)
            c.fill()
        c.translate(x, y); s = w / self.pow.get_width(); c.scale(s, h / self.pow.get_height()); c.set_source_surface(self.pow, 0, 0); c.get_source().set_filter(cairo.FILTER_NEAREST if s > 5 else cairo.FILTER_BILINEAR if s > .45 or self.chwyt else cairo.FILTER_GOOD); c.paint(); c.restore()
        if self.tryb == 'kadr':
            l, t, r, b = x + self.kadr[0] * w, y + self.kadr[1] * h, x + self.kadr[2] * w, y + self.kadr[3] * h; c.set_source_rgba(0, 0, 0, .55); c.rectangle(x, y, w, h); c.rectangle(l, t, r - l, b - t); c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.fill(); c.set_source_rgba(1, 1, 1, .45); c.set_line_width(1)
            for k in (1, 2): c.move_to(l + (r - l) * k / 3, t); c.line_to(l + (r - l) * k / 3, b); c.move_to(l, t + (b - t) * k / 3); c.line_to(r, t + (b - t) * k / 3)
            c.stroke(); c.set_source_rgb(1, 1, 1); c.set_line_width(1.6); c.rectangle(l, t, r - l, b - t); c.stroke(); c.set_line_width(4); c.set_line_cap(cairo.LINE_CAP_ROUND); d = min(24, (r - l) / 3, (b - t) / 3)
            for X, Y, a, e in ((l, t, 1, 1), (r, t, -1, 1), (l, b, 1, -1), (r, b, -1, -1)): c.move_to(X + a * d, Y); c.line_to(X, Y); c.line_to(X, Y + e * d)
            for X, Y, a, e in (((l + r) / 2, t, 1, 0), ((l + r) / 2, b, 1, 0), (l, (t + b) / 2, 0, 1), (r, (t + b) / 2, 0, 1)): c.move_to(X - a * d / 2, Y - e * d / 2); c.line_to(X + a * d / 2, Y + e * d / 2)
            c.stroke()
        else:
            c.save(); c.rectangle(x, y, w, h); c.clip()
            for n in self.wektory: rysuj_warstwe(c, n, x, y, w)
            if self.nowa: rysuj_warstwe(c, self.nowa, x, y, w)
            c.restore()
    # ------------------------------------------------ mysz
    def na_zdjeciu(self, x, y): a = self.ramka(); return (x - a[0]) / a[2], (y - a[1]) / a[2]
    def gdzie_kadr(self, x, y):
        a = self.ramka(); l, t, r, b = a[0] + self.kadr[0] * a[2], a[1] + self.kadr[1] * a[3], a[0] + self.kadr[2] * a[2], a[1] + self.kadr[3] * a[3]; m = 20; s = ('l' if abs(x - l) < m else 'r' if abs(x - r) < m else '') if t - m < y < b + m else ''; g = ('t' if abs(y - t) < m else 'b' if abs(y - b) < m else '') if l - m < x < r + m else ''; return s + g or ('wn' if l < x < r and t < y < b else '')
    def nad(self, _c, x, y):
        self.mysz = (x, y); n = {'lt': 'nw-resize', 'rb': 'se-resize', 'rt': 'ne-resize', 'lb': 'sw-resize', 'l': 'w-resize', 'r': 'e-resize', 't': 'n-resize', 'b': 's-resize', 'wn': 'move'}.get(self.gdzie_kadr(x, y)) if self.tryb == 'kadr' else 'crosshair' if self.tryb == 'rysuj' else 'grab' if self.zoom else None; self.set_cursor(Gdk.Cursor.new_from_name(n) if n else None)
    def start(self, _g, x, y):
        self.grab_focus()
        if self.tryb == 'kadr': self.chwyt = (self.gdzie_kadr(x, y), list(self.kadr), x, y)
        elif self.tryb == 'rysuj':
            if self.o.narz == 'tekst': self.o.wstaw_tekst(self.na_zdjeciu(x, y)); return
            self.chwyt = ('rys', x, y); self.nowa = {'typ': self.o.narz, 'pkt': [self.na_zdjeciu(x, y)], 'gr': self.o.grubosc, 'kolor': self.o.kolor}
        else: self.chwyt = ('pan', self.px, self.py)
    def ruch(self, _g, dx, dy):
        if not self.chwyt: return
        if self.chwyt[0] == 'pan': self.px, self.py = self.chwyt[1] + dx, self.chwyt[2] + dy; self.granice() if self.zoom else (setattr(self, 'px', 0), setattr(self, 'py', 0))
        elif self.chwyt[0] == 'rys':
            p = self.na_zdjeciu(self.chwyt[1] + dx, self.chwyt[2] + dy)
            if self.nowa['typ'] in ('pioro', 'zakreslacz'): self.nowa['pkt'].append(p)
            else: self.nowa['pkt'][1:] = [p]
        else:
            g, k, _x, _y = self.chwyt; a = self.ramka(); u, v = dx / a[2], dy / a[3]; l, t, r, b = k; M = .03
            if g == 'wn': u = max(-l, min(1 - r, u)); v = max(-t, min(1 - b, v)); self.kadr = [l + u, t + v, r + u, b + v]
            elif g:
                if 'l' in g: l = max(0, min(r - M, l + u))
                if 'r' in g: r = min(1, max(l + M, r + u))
                if 't' in g: t = max(0, min(b - M, t + v))
                if 'b' in g: b = min(1, max(t + M, b + v))
                if self.prop:   # stale proporcje: druga krawedz idzie za pierwsza
                    f = self.prop * a[3] / a[2]
                    if 'l' in g or 'r' in g:
                        h = (r - l) / f; h = min(h, b if 't' in g else 1 - t); s = h * f; l, r = (r - s, r) if 'l' in g else (l, l + s); t, b = (b - h, b) if 't' in g else (t, t + h)
                    else: s = min((b - t) * f, 1); h = s / f; m = (l + r) / 2; l = max(0, min(1 - s, m - s / 2)); r = l + s; t, b = (b - h, b) if 't' in g else (t, t + h)
                self.kadr = [l, t, r, b]
        self.queue_draw()
    def koniec(self, *_x):
        c, self.chwyt = self.chwyt, None
        if c and c[0] == 'rys' and self.nowa: n, self.nowa = self.nowa, None; len(n['pkt']) > 1 and self.o.dodaj_warstwe(n)
        elif c and self.tryb == 'kadr': self.o.kadr_zmieniony()
        self.queue_draw()
    def dopasuj_kadr(self, prop):
        """Najwiekszy kadr o podanych proporcjach na srodku."""
        self.prop = prop
        if prop: f = prop * self.rozm[1] / self.rozm[0]; w, h = (1, 1 / f) if f >= 1 else (f, 1); self.kadr = [(1 - w) / 2, (1 - h) / 2, (1 + w) / 2, (1 + h) / 2]
        self.queue_draw()

class Okno(Adw.ApplicationWindow):
    def __init__(self, app, plik=None):
        super().__init__(application=app, title='MistFoto', width_request=360, height_request=320); styl.rozmiar_okna(self, *self.pod_zdjecie(plik)); self.add_css_class('mist'); self.add_css_class('foto'); self.p = None; self.lista = []; self.maly = None; self.przezroczyste = False; self.s = F.kopia(F.PUSTY); self.hist = []; self.przod = []; self.narz = 'pioro'; self.kolor = FARBY[0]; self.grubosc = .008; self.nr = 0; self.edycja = False; self.zam = False; self.animacja = 0; self.czeka = False
        U.ciemny() and self.add_css_class('ciemne'); g = Adw.HeaderBar(); self.tyt = Adw.WindowTitle(title='MistFoto'); g.set_title_widget(self.tyt); B = lambda i, t, a: Gtk.Button(icon_name=i, tooltip_text=t, action_name='win.' + a); self.b_otw = B('document-open-symbolic', _('Otwórz (Ctrl+O)'), 'otworz'); self.b_cof, self.b_pon = B('edit-undo-symbolic', _('Cofnij'), 'cofnij'), B('edit-redo-symbolic', _('Ponów'), 'ponow'); [g.pack_start(x) for x in (self.b_otw, self.b_cof, self.b_pon)]
        m = Gio.Menu(); a = Gio.Menu(); [a.append(t, 'win.' + n) for t, n in ((_('Ustaw jako tapetę'), 'tapeta'), (_('Zamień na…'), 'zamien'), (_('Kopiuj zdjęcie'), 'kopiuj'))]; b = Gio.Menu(); [b.append(t, 'win.' + n) for t, n in ((_('Pokaż w Plikach'), 'pliki'), (_('Właściwości'), 'wlasc'), (_('Przenieś do kosza'), 'kosz'))]; m.append_section(None, a); m.append_section(None, b); self.b_menu = Gtk.MenuButton(icon_name='open-menu-symbolic', menu_model=m, tooltip_text=_('Menu')); g.pack_end(self.b_menu)
        z = Gio.Menu(); z.append(_('Zapisz kopię…'), 'win.kopia'); z.append(_('Zapisz (zastąp oryginał)'), 'win.zapisz'); self.b_zap = Adw.SplitButton(label=_('Zapisz kopię'), menu_model=z, visible=False); self.b_zap.add_css_class('suggested-action'); self.b_zap.connect('clicked', lambda _x: self.zapisz_kopie()); g.pack_end(self.b_zap); self.b_ed = Gtk.ToggleButton(child=Adw.ButtonContent(icon_name='document-edit-symbolic', label=_('Edytuj'))); self.b_ed.connect('toggled', lambda b: self.tryb_edycji(b.get_active())); g.pack_end(self.b_ed)
        self.pl = Plotno(self); ov = Gtk.Overlay(child=self.pl); self.pas = Gtk.Box(spacing=2, halign=Gtk.Align.CENTER, valign=Gtk.Align.END); self.pas.add_css_class('pasek-foto'); self.ile = Gtk.Button(css_classes=['flat'], tooltip_text=_('Dopasuj do okna'), width_request=66); self.ile.connect('clicked', lambda _x: self.pl.powieksz(None if self.pl.zoom else 1.0)); F_ = lambda i, t, f: (lambda b: (b.connect('clicked', lambda _x: f()), b)[1])(Gtk.Button(icon_name=i, tooltip_text=t, css_classes=['flat', 'circular']))
        self.b_pop, self.b_nas = F_('go-previous-symbolic', _('Poprzednie zdjęcie'), lambda: self.obok(-1)), F_('go-next-symbolic', _('Następne zdjęcie'), lambda: self.obok(1)); self.b_przed = Gtk.Button(icon_name='view-reveal-symbolic', tooltip_text=_('Przytrzymaj, żeby zobaczyć oryginał'), css_classes=['flat', 'circular'], visible=False); q = Gtk.GestureClick(propagation_phase=Gtk.PropagationPhase.CAPTURE); q.connect('pressed', lambda *_x: self.pokaz_przed(True)); q.connect('released', lambda *_x: self.pokaz_przed(False)); q.connect('cancel', lambda *_x: self.pokaz_przed(False)); self.b_przed.add_controller(q)
        [self.pas.append(x) for x in (self.b_pop, F_('zoom-out-symbolic', _('Pomniejsz'), lambda: self.pl.powieksz(self.pl.skala() / 1.25)), self.ile, F_('zoom-in-symbolic', _('Powiększ'), lambda: self.pl.powieksz(self.pl.skala() * 1.25)), self.b_przed, F_('view-fullscreen-symbolic', _('Pełny ekran (F11)'), self.pelny), self.b_nas)]; ov.add_overlay(self.pas)
        self.pusto = Adw.StatusPage(icon_name='mistos-foto', title='MistFoto', description=_('Otwórz zdjęcie albo przeciągnij je tutaj.')); o = Gtk.Button(label=_('Otwórz zdjęcie'), action_name='win.otworz', css_classes=['pill'], halign=Gtk.Align.CENTER); self.pusto.set_child(o); self.stos = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=170); plik and self.stos.add_named(Gtk.Box(css_classes=['plotno']), 'czeka'); self.stos.add_named(self.pusto, 'pusto'); self.stos.add_named(ov, 'zdjecie'); self.podzial = Gtk.Box(); self.panel = self.bok(); self.panel.set_vexpand(False); self.panel.set_hexpand(False); self.panel.set_size_request(300, -1); self.panel.set_visible(False); self.podzial.append(self.stos); self.podzial.append(self.panel); self.dymki = Adw.ToastOverlay(child=self.podzial); self.widok = Adw.ToolbarView(content=self.dymki); self.widok.add_top_bar(g); self.set_content(self.widok)
        b = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 680sp'))   # waskie okno: narzedzia pod zdjeciem, przyciski bez napisow
        for o, w, v in ((self.podzial, 'orientation', Gtk.Orientation.VERTICAL), (self.panel, 'width-request', -1), (self.panel, 'height-request', 270), (self.b_ed.get_child(), 'label', ''), (self.b_zap, 'icon-name', 'document-save-symbolic')): b.add_setter(o, w, v)
        self.add_breakpoint(b)
        for n, f, sk in (('otworz', self.otworz_okno, ['<Control>o']), ('cofnij', self.cofnij, ['<Control>z']), ('ponow', self.ponow, ['<Control><Shift>z', '<Control>y']), ('zapisz', self.zapisz, ['<Control>s']), ('kopia', self.zapisz_kopie, ['<Control><Shift>s']), ('tapeta', self.tapeta, []), ('zamien', lambda: self.p and subprocess.Popen(['mistos-plik', 'zamien', self.p], start_new_session=True), []), ('kopiuj', self.kopiuj, ['<Control>c']), ('pliki', lambda: self.p and Gtk.FileLauncher(file=Gio.File.new_for_path(self.p)).open_containing_folder(self, None, None), []), ('wlasc', lambda: self.p and subprocess.Popen(['mistos-plik', 'wlasciwosci', self.p], start_new_session=True), ['<Alt>Return']), ('kosz', self.kosz, []), ('pelny', self.pelny, ['F11'])): a = Gio.SimpleAction.new(n, None); a.connect('activate', lambda _a, _p, f=f: f()); self.add_action(a); sk and app.set_accels_for_action('win.' + n, sk)
        k = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.BUBBLE); k.connect('key-pressed', self.klawisz); self.add_controller(k); d = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY); d.connect('drop', lambda _c, v, *_a: (self.otworz(v.get_files()[0].get_path()), True)[1]); self.add_controller(d); self.connect('close-request', self.zamykanie); self.przyciski()
    # ------------------------------------------------ plik
    @staticmethod
    def pod_zdjecie(p):
        """Okno od razu w proporcjach zdjecia, wiec po wczytaniu nic nie skacze."""
        try:
            from PIL import Image
            with Image.open(p) as i: w, h = i.size; o = i.getexif().get(0x0112, 1)
            if o in (5, 6, 7, 8): w, h = h, w
        except (OSError, ValueError, AttributeError, SyntaxError): return 1120, 780
        m = Gdk.Display.get_default().get_monitors().get_item(0); g = m.get_geometry() if m else None; W, H = (g.width * .78, g.height * .80 - 110) if g else (1120, 700); k = min(W / w, H / h, 1.0 if max(w, h) > 700 else 700 / max(w, h)); return max(640, round(w * k) + 24), max(460, round(h * k) + 71)
    def otworz_okno(self):
        f = Gtk.FileFilter(name=_('Zdjęcia')); f.add_mime_type('image/*')
        def koniec(d, r):
            try: self.otworz(d.open_finish(r).get_path())
            except GLib.Error: pass   # anulowano
        d = Wybor(title=_('Otwórz zdjęcie'), default_filter=f); self.p and d.set_initial_folder(Gio.File.new_for_path(os.path.dirname(self.p))); d.open(self, None, koniec)
    def otworz(self, p, lista=True):
        if self.zmienione() and not self.zam: self.pytaj(lambda: self.otworz(p, lista)); return
        self.zam = False; p = os.path.abspath(p); self.nr += 1; n = self.nr; self.edycja and self.b_ed.set_active(False)
        if lista:
            try: self.lista = sorted((e.path for e in os.scandir(os.path.dirname(p)) if e.name.lower().endswith(F.ROZ) and not e.name.startswith('.')), key=lambda x: GLib.utf8_collate_key_for_filename(os.path.basename(x), -1))
            except OSError: self.lista = [p]
        def praca():
            try: m = F.wczytaj(p, MALY); rozm = self.pelny_rozmiar(p, m); kl = F.klatki(p)
            except (OSError, ValueError, MemoryError) as e: na_okno(zle, str(e)); return
            na_okno(jest, m, rozm, kl)
        def zle(e):
            if self.p is None: self.stos.set_visible_child_name('pusto')
            if n == self.nr: blad(self, _('Nie udało się otworzyć {}').format(os.path.basename(p)), e)
        def jest(m, rozm, kl):
            if n != self.nr: return
            self.p, self.maly, self.pelne = p, m, rozm; self.s = F.kopia(F.PUSTY); self.hist, self.przod = [], []; self.przezroczyste = m.mode == 'RGBA'; self.stos.set_visible_child_name('zdjecie'); self.pl.zoom = None; self.pl.px = self.pl.py = 0; self.pl.ustaw(m, rozm, True); self.pl.wektory = []; self.przyciski(); self.po_zoomie(); self.tyt.set_title(os.path.basename(p)); self.tyt.set_subtitle(f'{rozm[0]} × {rozm[1]} · {GLib.format_size(os.path.getsize(p))}' + (f' · {self.lista.index(p) + 1} / {len(self.lista)}' if p in self.lista and len(self.lista) > 1 else '')); Gtk.RecentManager.get_default().add_item(GLib.filename_to_uri(p)); self.pl.grab_focus(); self.animacja and GLib.source_remove(self.animacja); self.animacja = 0; self.ostre = False
            if kl: self.graj([(powierzchnia(f), ms) for f, ms in kl], 0)
        threading.Thread(target=praca, daemon=True).start()
    def pelny_rozmiar(self, p, m):
        from PIL import Image
        try: i = Image.open(p); w, h = i.size; o = i.getexif().get(0x0112, 1); return (h, w) if o in (5, 6, 7, 8) else (w, h)
        except (OSError, ValueError): return m.size
    def graj(self, kl, k):
        def krok():
            self.animacja = 0
            if not self.edycja and self.pl.pow: self.pl.pow = kl[k][0]; self.pl.queue_draw(); self.graj(kl, (k + 1) % len(kl))
            return False
        self.animacja = GLib.timeout_add(kl[k - 1][1] if k else 1, krok)
    def obok(self, o):
        if self.lista and self.p in self.lista and len(self.lista) > 1: self.otworz(self.lista[(self.lista.index(self.p) + o) % len(self.lista)], False)
    def po_zoomie(self):
        """Przy duzym powiekszeniu wczytuje pelny rozmiar, zeby bylo widac szczegoly."""
        self.ile.set_label(f'{round(self.pl.skala() * 100)}%')
        if self.p and self.pl.zoom and not self.edycja and not self.ostre and not self.animacja and self.pl.skala() * self.pelne[0] > self.maly.size[0] * 1.2 and self.pelne[0] * self.pelne[1] < 60_000_000:
            self.ostre = True; n = self.nr
            def praca():
                try: i = F.wczytaj(self.p)
                except (OSError, ValueError, MemoryError): return
                na_okno(lambda: n == self.nr and not self.edycja and self.pl.ustaw(i, self.pelne) and False)
            threading.Thread(target=praca, daemon=True).start()
    def klawisz(self, _c, k, _s, st):
        n = Gdk.keyval_name(k); f = {'Left': lambda: self.obok(-1), 'Right': lambda: self.obok(1), 'plus': lambda: self.pl.powieksz(self.pl.skala() * 1.25), 'equal': lambda: self.pl.powieksz(self.pl.skala() * 1.25), 'minus': lambda: self.pl.powieksz(self.pl.skala() / 1.25), '0': lambda: self.pl.powieksz(None), 'Delete': self.kosz, 'e': lambda: self.b_ed.set_active(not self.edycja), 'Escape': lambda: self.is_fullscreen() and self.pelny()}.get(n)
        if not f or st & Gdk.ModifierType.CONTROL_MASK or isinstance(self.get_focus(), Gtk.Text) or self.edycja and n in ('Left', 'Right', 'Delete'): return False
        f(); return True
    def pelny(self): p = not self.is_fullscreen(); self.fullscreen() if p else self.unfullscreen(); self.widok.set_reveal_top_bars(not p); self.add_css_class('ciemne') if p or U.ciemny() else self.remove_css_class('ciemne')
    def przyciski(self):
        j = bool(self.p); w = len(self.lista) > 1 and not self.edycja; [x.set_visible(w) for x in (self.b_pop, self.b_nas)]; [x.set_visible(self.edycja) for x in (self.b_cof, self.b_pon, self.b_zap, self.b_przed)]; self.b_menu.set_visible(j and not self.edycja); self.b_ed.set_visible(j); self.b_otw.set_visible(not self.edycja); self.b_cof.set_sensitive(bool(self.hist)); self.b_pon.set_sensitive(bool(self.przod)); self.b_zap.set_sensitive(self.zmienione())
    def zmienione(self): return self.p is not None and self.s != F.PUSTY
    def dymek(self, x): self.dymki.add_toast(Adw.Toast(title=x, timeout=2))
    def pytaj(self, dalej):
        d = Adw.AlertDialog(heading=_('Zapisać zmiany?'), body=_('Zdjęcie {} ma niezapisane zmiany.').format(os.path.basename(self.p))); [d.add_response(a, b) for a, b in (('wroc', _('Anuluj')), ('nie', _('Odrzuć zmiany')), ('tak', _('Zapisz kopię')))]; d.set_response_appearance('nie', Adw.ResponseAppearance.DESTRUCTIVE); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_close_response('wroc')
        def odp(_d, r):
            if r == 'nie': self.zam = True; dalej()
            elif r == 'tak': self.zapisz_kopie(lambda: (setattr(self, 'zam', True), dalej()))
        d.connect('response', odp); d.present(self)
    def zamykanie(self, _x):
        if self.zmienione() and not self.zam: self.pytaj(self.close); return True
        return False
    def zapisz_do(self, cel, po=None):
        s, z = F.kopia(self.s), self.p; self.b_zap.set_sensitive(False); self.dymek(_('Zapisuję…'))
        def praca():
            try: r = F.zapisz(z, cel, s); na_okno(ok, r)
            except (OSError, ValueError, MemoryError) as e: na_okno(lambda e=str(e): (blad(self, _('Nie udało się zapisać'), e), self.przyciski()) and False)
        def ok(r):
            profil.dodaj('foto'); self.s = F.kopia(F.PUSTY); self.zam = True; self.dymek(_('Zapisano: {}').format(os.path.basename(cel))); po() if po else self.otworz(cel)
        threading.Thread(target=praca, daemon=True).start()
    def zapisz(self):
        if not self.zmienione(): return
        if os.path.splitext(self.p)[1].lower() not in ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff'): self.zapisz_kopie(); return
        d = Adw.AlertDialog(heading=_('Zastąpić oryginał?'), body=_('Zdjęcie {} zostanie zmienione na stałe. Bezpieczniej jest zapisać kopię.').format(os.path.basename(self.p))); d.add_response('nie', _('Anuluj')); d.add_response('kopia', _('Zapisz kopię')); d.add_response('tak', _('Zastąp')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE); d.connect('response', lambda _d, r: self.zapisz_do(self.p) if r == 'tak' else r == 'kopia' and self.zapisz_kopie()); d.present(self)
    def zapisz_kopie(self, po=None):
        if not self.p: return
        b, e = os.path.splitext(self.p); e = e if e.lower() in ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff') else '.png'; n = b + _(' (zmienione)') + e; i = 2
        while os.path.exists(n): n = f'{b}{_(" (zmienione)")[:-1]} {i}){e}'; i += 1
        def koniec(d, r):
            try: self.zapisz_do(d.save_finish(r).get_path(), po)
            except GLib.Error: pass   # anulowano
        d = Wybor(title=_('Zapisz kopię'), initial_name=os.path.basename(n)); d.set_initial_folder(Gio.File.new_for_path(os.path.dirname(self.p))); d.save(self, None, koniec)
    def tapeta(self): u = GLib.filename_to_uri(self.p); T = 'org.gnome.desktop.background'; U.zapisz(T, 'picture-uri', u); U.zapisz(T, 'picture-uri-dark', u); U.zapisz(T, 'picture-options', 'zoom'); U.zapisz(U.PULPIT, 'animowane-tlo', 'brak'); self.dymek(_('Tapeta zmieniona'))
    def kopiuj(self): self.maly and self.get_clipboard().set(tekstura(F.zloz(self.maly, self.s))) or self.dymek(_('Skopiowano'))
    def kosz(self):
        if not self.p or self.edycja: return
        p = self.p; i = self.lista.index(p) if p in self.lista else 0
        try: Gio.File.new_for_path(p).trash(None)
        except GLib.Error as e: blad(self, _('Nie udało się usunąć'), e.message); return
        self.dymek(_('W koszu: {}').format(os.path.basename(p))); self.lista = [x for x in self.lista if x != p]
        if self.lista: self.otworz(self.lista[i % len(self.lista)], False)
        else: self.p = None; self.stos.set_visible_child_name('pusto'); self.tyt.set_title('MistFoto'); self.tyt.set_subtitle(''); self.przyciski()
    # ------------------------------------------------ edycja
    def tryb_edycji(self, w):
        if w == self.edycja or not self.p: return
        if not w and self.zmienione() and not self.zam: self.b_ed.set_active(True); self.pytaj(lambda: (setattr(self, 's', F.kopia(F.PUSTY)), self.b_ed.set_active(False))); return
        self.edycja = w; self.panel.set_visible(w); self.ostre = False; self.pl.powieksz(None); self.zak.set_visible_child_name('popraw'); self.zmien_zakladke(); self.przyciski(); w and self.miniatury()
        if not w: self.zam = False; self.pl.tryb = 'widok'; self.pl.wektory = []; self.pl.ustaw(self.maly, self.pelne)
    def bok(self):
        self.zak = Adw.ViewStack(vexpand=True); self.suw = {}; v = self.strona('popraw', _('Popraw'), 'display-brightness-symbolic'); b = Gtk.Button(child=Adw.ButtonContent(icon_name='starred-symbolic', label=_('Ulepsz automatycznie')), css_classes=['pill']); b.connect('clicked', lambda _x: self.zmien(korekty=F.ulepsz(F.uklad(self.maly, self.s)))); v.append(b)
        for k, n in NAZWY:
            s = Suwak(_(n), -100, 100, 1, lambda x, k=k: self.korekta(k, round(x))); v.append(s); self.suw[k] = s
        v = self.strona('filtry', _('Filtry'), 'preferences-color-symbolic'); self.fil = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=3, max_children_per_line=3, column_spacing=6, row_spacing=8); v.append(self.fil); self.fil_b = {}; gr = None
        for k, (n, _d, _b) in F.FILTRY.items(): o = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, width_request=74, height_request=62); q = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5); q.append(o); q.append(Gtk.Label(label=_(n), ellipsize=Pango.EllipsizeMode.END)); b = Gtk.ToggleButton(child=q, group=gr, active=k == 'brak', css_classes=['filtr', 'flat']); gr = gr or b; b.connect('clicked', lambda _x, k=k: self.zmien(filtr=k)); self.fil.append(Gtk.FlowBoxChild(child=b, focusable=False)); self.fil_b[k] = (b, o)
        v = self.strona('kadr', _('Kadruj'), 'edit-cut-symbolic'); h = Gtk.Box(spacing=8, homogeneous=True); O = lambda i, t, f: (lambda b: (b.connect('clicked', lambda _x: f()), b)[1])(Gtk.Button(icon_name=i, tooltip_text=t)); [h.append(x) for x in (O('object-rotate-left-symbolic', _('Obróć w lewo'), lambda: self.obroc(270)), O('object-rotate-right-symbolic', _('Obróć w prawo'), lambda: self.obroc(90)), O('object-flip-horizontal-symbolic', _('Odbij w poziomie'), lambda: self.odbij('poziom')), O('object-flip-vertical-symbolic', _('Odbij w pionie'), lambda: self.odbij('pion')))]; v.append(h)
        v.append(Gtk.Label(label=_('Proporcje'), xalign=0, css_classes=['kor-nazwa'])); w = Adw.WrapBox(child_spacing=6, line_spacing=6); gr = None
        for n, p in PROPORCJE: b = Gtk.ToggleButton(label=_(n), group=gr, active=p is None, css_classes=['zakladka']); gr = gr or b; b.connect('clicked', lambda _x, p=p: (self.pl.dopasuj_kadr(self.pl.rozm[0] / self.pl.rozm[1] if p == 0 else p), self.kadr_zmieniony())); w.append(b)
        v.append(w); self.pro = Suwak(_('Wyprostuj'), -20, 20, .5, lambda x: self.s['prosto'] != x and self.zmien(prosto=float(x)), jedn='°'); v.append(self.pro); b = Gtk.Button(label=_('Całe zdjęcie'), css_classes=['pill']); b.connect('clicked', lambda _x: (setattr(self.pl, 'kadr', [0, 0, 1, 1]), self.kadr_zmieniony(), self.pl.queue_draw())); v.append(b)
        v = self.strona('rysuj', _('Rysuj'), 'document-edit-symbolic'); w = Adw.WrapBox(child_spacing=6, line_spacing=6); gr = None
        for k, i, n in NARZ: b = Gtk.ToggleButton(icon_name=i, tooltip_text=_(n), group=gr, active=k == self.narz, css_classes=['narz']); gr = gr or b; b.connect('toggled', lambda b, k=k, n=n: b.get_active() and (setattr(self, 'narz', k), self.narz_op.set_label(_(n)))); w.append(b)
        v.append(w); self.narz_op = Gtk.Label(label=_('Pióro'), xalign=0, css_classes=['kor-nazwa']); v.append(self.narz_op); w = Adw.WrapBox(child_spacing=8, line_spacing=8); gr = None
        for i, k in enumerate(FARBY): b = Gtk.ToggleButton(group=gr, active=i == 0, css_classes=['farba', f'farba-{i}']); gr = gr or b; b.connect('toggled', lambda b, k=k: b.get_active() and setattr(self, 'kolor', k)); w.append(b)
        v.append(w); g = Suwak(_('Grubość i wielkość tekstu'), 1, 40, 1, lambda x: setattr(self, 'grubosc', x / 1000), znak=False, zero=1); g.ustaw(8); v.append(g); self.tek = Gtk.Entry(placeholder_text=_('Tekst do wstawienia')); v.append(self.tek); v.append(Gtk.Label(label=_('Rysuj na zdjęciu. Tekst: wpisz go, wybierz narzędzie Tekst i kliknij miejsce. Zamaż: zaznacz twarz albo numer.'), wrap=True, xalign=0, css_classes=['dim-label'])); b = Gtk.Button(label=_('Usuń wszystkie rysunki'), css_classes=['pill']); b.connect('clicked', lambda _x: self.zmien(warstwy=[])); v.append(b)
        v = self.strona('rozmiar', _('Rozmiar'), 'view-fullscreen-symbolic'); gp = Adw.PreferencesGroup(); self.r_w, self.r_h = (Adw.SpinRow.new_with_range(1, 30000, 1) for _i in 'wh'); self.r_w.set_title(_('Szerokość')); self.r_h.set_title(_('Wysokość')); self.r_k = Adw.SwitchRow(title=_('Zachowaj proporcje'), active=True); [gp.add(x) for x in (self.r_w, self.r_h, self.r_k)]; v.append(gp); self.r_w.connect('notify::value', lambda *_x: self.rozmiar('w')); self.r_h.connect('notify::value', lambda *_x: self.rozmiar('h')); w = Adw.WrapBox(child_spacing=6, line_spacing=6); [w.append((lambda b: (b.connect('clicked', lambda _x, p=p: self.procent(p)), b)[1])(Gtk.Button(label=f'{p}%', css_classes=['zakladka']))) for p in (100, 75, 50, 25)]; v.append(w); v.append(Gtk.Label(label=_('Nowy rozmiar zobaczysz po zapisaniu.'), wrap=True, xalign=0, css_classes=['dim-label']))
        prz = Adw.InlineViewSwitcher(stack=self.zak, display_mode=Adw.InlineViewSwitcherDisplayMode.ICONS, halign=Gtk.Align.CENTER, margin_top=10, margin_bottom=4) if hasattr(Adw, 'InlineViewSwitcher') else Adw.ViewSwitcher(stack=self.zak); self.nag = Gtk.Label(css_classes=['heading'], margin_top=6); self.zak.connect('notify::visible-child-name', lambda *_x: self.zmien_zakladke()); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); b.add_css_class('bok'); [b.append(x) for x in (prz, self.nag, self.zak)]; return b
    def strona(self, i, t, ik): v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_start=16, margin_end=16, margin_top=12, margin_bottom=18); p = self.zak.add_titled(Gtk.ScrolledWindow(child=v, hscrollbar_policy=Gtk.PolicyType.NEVER), i, t); p.set_icon_name(ik); return v
    def zmien_zakladke(self):
        if not self.edycja or not self.maly: return
        n = self.zak.get_visible_child_name(); self.nag.set_label(self.zak.get_page(self.zak.get_visible_child()).get_title()); self.pl.tryb = {'kadr': 'kadr', 'rysuj': 'rysuj'}.get(n, 'widok'); self.pl.kadr = list(self.s['kadr']); self.pl.powieksz(None); self.odswiez()
        if n == 'rozmiar': w, h = self.s['rozmiar'] or self.wynik_rozmiar(); self.cicho = True; self.r_w.set_value(w); self.r_h.set_value(h); self.cicho = False
    def wynik_rozmiar(self): w, h = self.pelne; w, h = (h, w) if self.s['obrot'] in (90, 270) else (w, h); k = self.s['kadr']; return max(1, round(w * (k[2] - k[0]))), max(1, round(h * (k[3] - k[1])))
    def rozmiar(self, co):
        if getattr(self, 'cicho', True) or not self.maly: return
        W, H = self.wynik_rozmiar(); w, h = round(self.r_w.get_value()), round(self.r_h.get_value()); self.cicho = True
        if self.r_k.get_active():
            if co == 'w': h = max(1, round(w * H / W)); self.r_h.set_value(h)
            else: w = max(1, round(h * W / H)); self.r_w.set_value(w)
        self.cicho = False; self.zmien(rozmiar=None if (w, h) == (W, H) else (w, h))
    def procent(self, p): W, H = self.wynik_rozmiar(); self.cicho = True; self.r_w.set_value(max(1, W * p // 100)); self.r_h.set_value(max(1, H * p // 100)); self.cicho = False; self.zmien(rozmiar=None if p == 100 else (max(1, W * p // 100), max(1, H * p // 100)))
    def zmien(self, **z):
        """Kazda zmiana trafia do historii; szybkie ruchy jednego suwaka to jeden krok."""
        if all(self.s[k] == v for k, v in z.items()): return
        t = GLib.get_monotonic_time(); k = tuple(z)
        if not (self.hist and getattr(self, 'ost', None) == k and t - self.ost_t < 900_000 and k not in (('warstwy',), ('filtr',))): self.hist.append(F.kopia(self.s)); self.hist = self.hist[-60:]
        self.ost, self.ost_t = k, t; self.przod = []; self.s.update(F.kopia(z)); self.zam = False; self.do_suwakow(); self.przyciski(); self.odswiez()
    def korekta(self, k, v):
        if self.s['korekty'][k] != v and self.maly: self.zmien(korekty={**self.s['korekty'], k: v})
    def do_suwakow(self): [s.v != self.s['korekty'][k] and s.ustaw(self.s['korekty'][k]) for k, s in self.suw.items()]; self.pro.ustaw(self.s['prosto']); self.fil_b[self.s['filtr']][0].set_active(True)
    def cofnij(self):
        if self.hist: self.przod.append(self.s); self.s = self.hist.pop(); self.po_historii()
    def ponow(self):
        if self.przod: self.hist.append(self.s); self.s = self.przod.pop(); self.po_historii()
    def po_historii(self): self.ost = None; self.do_suwakow(); self.pl.kadr = list(self.s['kadr']); self.przyciski(); self.odswiez()
    def odswiez(self):
        """Podglad liczy sie raz na obrot petli, wiec suwak nie czeka na zalegle klatki."""
        if self.czeka: return
        self.czeka = True
        def licz():
            self.czeka = False
            if not self.maly or not self.edycja: return False
            k = self.pl.tryb == 'kadr'; ile = F.podzial(self.s['warstwy']); i = F.zloz(self.maly, self.s, not k, ile); self.pl.wektory = [] if k else self.s['warstwy'][ile:]; w, h = self.pelne; self.pl.ustaw(i, (((h, w) if self.s['obrot'] in (90, 270) else (w, h)) if k else self.wynik_rozmiar())); self.po_zoomie(); return False
        GLib.idle_add(licz, priority=GLib.PRIORITY_DEFAULT_IDLE)
    def pokaz_przed(self, w): self.maly and ((setattr(self.pl, 'wektory', []), self.pl.ustaw(self.maly, self.pelne)) if w else self.odswiez())
    def miniatury(self):
        m = F.uklad(self.maly, self.s).copy(); m.thumbnail((170, 170))
        for k, (_b, o) in self.fil_b.items(): o.set_paintable(tekstura(F.zloz(m, {**F.kopia(F.PUSTY), 'filtr': k})))
    def przenies(self, f, k):
        """Rysunki po zmianie ukladu: f przelicza punkt, k to stosunek starej szerokosci do nowej."""
        return [{**w, 'pkt': [f(x, y) for x, y in w['pkt']], **({'gr': w['gr'] * k} if 'gr' in w else {})} for w in self.s['warstwy']]
    def kadr_zmieniony(self):
        n = tuple(max(0.0, min(1.0, float(x))) for x in self.pl.kadr); o = self.s['kadr']; W, H = self.pelne if self.s['obrot'] in (0, 180) else self.pelne[::-1]; a, b = (o[2] - o[0]) * W, (n[2] - n[0]) * W
        self.zmien(kadr=n, warstwy=self.przenies(lambda x, y: ((x * a + (o[0] - n[0]) * W) / b, (y * a + (o[1] - n[1]) * H) / b), a / b))
    def obroc(self, o):
        """Kadr i rysunki obracaja sie razem ze zdjeciem."""
        l, t, r, b = self.s['kadr']; k = (1 - b, l, 1 - t, r) if o == 90 else (t, 1 - r, b, 1 - l); p = self.s['poziom'] != self.s['pion']; w, h = self.wynik_rozmiar(); q = w / h; self.pl.kadr = list(k); r = self.s['rozmiar']
        self.zmien(obrot=(self.s['obrot'] + (360 - o if p else o)) % 360, kadr=tuple(k), warstwy=self.przenies((lambda x, y: (1 - y * q, x * q)) if o == 90 else (lambda x, y: (y * q, (1 - x) * q)), q), rozmiar=r and (r[1], r[0])); self.pl.prop = None
    def odbij(self, k): l, t, r, b = self.s['kadr']; n = (1 - r, t, 1 - l, b) if k == 'poziom' else (l, 1 - b, r, 1 - t); w, h = self.wynik_rozmiar(); self.pl.kadr = list(n); self.zmien(**{k: not self.s[k]}, kadr=n, warstwy=self.przenies((lambda x, y: (1 - x, y)) if k == 'poziom' else (lambda x, y: (x, h / w - y)), 1))
    def dodaj_warstwe(self, w): self.zmien(warstwy=self.s['warstwy'] + [w])
    def wstaw_tekst(self, p):
        t = self.tek.get_text().strip()
        if not t: self.tek.grab_focus(); self.dymek(_('Najpierw wpisz tekst w polu po prawej')); return
        self.dodaj_warstwe({'typ': 'tekst', 'pkt': [p], 'gr': max(.02, self.grubosc * 6), 'kolor': self.kolor, 'tekst': t, 'obrys': 1})

def main():
    app = Adw.Application(application_id='pl.mistos.foto', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    def start(a, cl):
        styl.zaloz(a, STYL); arg = [cl.create_file_for_arg(x).get_path() for x in cl.get_arguments()[1:] if not x.startswith('--')]; o = a.get_active_window()
        if o is None or (arg and not isinstance(o, Okno)): o = Okno(a, next((x for x in arg if x), None))
        o.present(); arg and arg[0] and o.otworz(arg[0]); '--edytuj' in cl.get_arguments() and GLib.timeout_add(900, lambda: o.b_ed.set_active(True) and False); return 0
    app.connect('command-line', start); sys.exit(app.run(sys.argv))
if __name__ == '__main__': main()
