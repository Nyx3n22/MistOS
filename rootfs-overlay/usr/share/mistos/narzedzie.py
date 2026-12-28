"""Wspolny szkielet okien narzedzi MistOS (Menedzer zadan, Menedzer urzadzen, Kosz): panel boczny, duzy tytul strony i miejsce na przyciski."""
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gtk, Pango
import styl
from wspolne import kafelek

CSS = '''
.narz .bok { background: var(--sidebar-bg-color); border-right: 1px solid alpha(currentColor, .08); } .narz .bok .znak { padding: 0 8px 4px 16px; } .narz .bok .znak label { font-size: 15px; font-weight: 700; letter-spacing: -.1px; }
.narz .bok list { background: none; padding: 6px 10px; } .narz .bok list > row { border-radius: 11px; padding: 7px 9px; margin: 2px 0; } .narz .bok list > row:hover { background: alpha(currentColor, .055); } .narz .bok list > row:selected { background: alpha(currentColor, .10); color: inherit; } .narz .bok list > row label.poz { font-size: 14px; font-weight: 500; } .narz .bok list > row:selected label.poz { font-weight: 700; } .narz .bok .licznik { font-size: 13px; opacity: .55; font-variant-numeric: tabular-nums; } .narz .bok .licznik.uwaga { background: #e67e34; color: #fff; opacity: 1; border-radius: 99px; padding: 1px 7px; font-weight: 700; }
.narz .bok .stopka { font-size: 13px; opacity: .60; padding: 10px 18px 14px; } .narz .tyt { font-size: 23px; font-weight: 700; letter-spacing: -.4px; } .narz .podt { font-size: 13px; opacity: .62; }
.narz .karta { background: var(--card-bg-color); border: 1px solid alpha(currentColor, .085); border-radius: 15px; } .narz .drobne { font-size: 13px; opacity: .62; }
.narz.wasko .bok .poz, .narz.wasko .bok .licznik, .narz.wasko .bok .znak label, .narz.wasko .bok .stopka { opacity: 0; font-size: 0; min-width: 0; padding: 0; }
'''
class OknoNarzedzia(Adw.ApplicationWindow):
    def __init__(self, app, tytul, ikona, szer=1000, wys=700, klasa=''):
        super().__init__(application=app, title=tytul, width_request=380, height_request=360); styl.rozmiar_okna(self, szer, wys); [self.add_css_class(k) for k in ('mist', 'narz', klasa) if k]; self.pozycje = {}; self.obecna = None
        self.lista_bok = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE); self.lista_bok.connect('row-selected', lambda _l, r: r and self._wybrano(r.ident)); z = Gtk.Box(spacing=10, css_classes=['znak'], height_request=54); z.append(Gtk.Image(icon_name=ikona, pixel_size=22)); z.append(Gtk.Label(label=tytul, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END))
        self.stopka = Gtk.Label(xalign=0, wrap=True, css_classes=['stopka']); self.bok = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['bok'], width_request=222); self.bok.append(Gtk.WindowHandle(child=z)); self.bok.append(Gtk.ScrolledWindow(child=self.lista_bok, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); self.bok.append(self.stopka)
        self.tyt = Gtk.Label(xalign=0, css_classes=['tyt'], ellipsize=Pango.EllipsizeMode.END); self.podt = Gtk.Label(xalign=0, css_classes=['podt'], ellipsize=Pango.EllipsizeMode.END, visible=False); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True); v.append(self.tyt); v.append(self.podt)
        self.akcje = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER); g = Gtk.Box(spacing=10, margin_start=22, margin_end=10, margin_top=9, margin_bottom=5); g.append(v); g.append(self.akcje); g.append(Gtk.WindowControls(side=Gtk.PackType.END, valign=Gtk.Align.CENTER)); self.belka = Gtk.WindowHandle(child=g)
        self.stos = Gtk.Stack(vexpand=True, hexpand=True); self.dymki = Adw.ToastOverlay(child=self.stos); self.prawa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True); self.prawa.append(self.belka); self.prawa.append(self.dymki); r = Gtk.Box(); r.append(self.bok); r.append(self.prawa); self.set_content(r)
        b = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 780px')); b.connect('apply', lambda _b: self.waskie_okno(True)); b.connect('unapply', lambda _b: self.waskie_okno(False)); self.add_breakpoint(b)
    def waskie_okno(self, t): (self.add_css_class if t else self.remove_css_class)('wasko'); self.bok.set_size_request(58 if t else 222, -1)
    def dodaj(self, ident, nazwa, ik, strona=None, podt='', licznik=None):
        """Pozycja w panelu bocznym; strona moze byc wspolna dla kilku pozycji (wtedy zawartosc zmienia przy_zmianie)."""
        b = Gtk.Box(spacing=11); b.append(kafelek(*ik, maly=True)); b.append(Gtk.Label(label=nazwa, xalign=0, hexpand=True, css_classes=['poz'], ellipsize=Pango.EllipsizeMode.END)); l = Gtk.Label(label='' if licznik is None else str(licznik), css_classes=['licznik'], visible=licznik is not None); b.append(l); r = Gtk.ListBoxRow(child=b, tooltip_text=nazwa); r.ident = ident; r.nazwa = nazwa; r.podt = podt; r.licz = l; self.pozycje[ident] = r
        if strona is not None and not self.stos.get_child_by_name(ident): self.stos.add_named(strona, ident)
        self.lista_bok.append(r); return r
    def idz(self, ident): r = self.pozycje.get(ident); r and self.lista_bok.select_row(r)
    def _wybrano(self, ident):
        r = self.pozycje[ident]; self.obecna = ident; self.tyt.set_label(r.nazwa); self.podpis(r.podt); self.stos.get_child_by_name(ident) and self.stos.set_visible_child_name(ident); self.przy_zmianie(ident)
    def podpis(self, t): self.podt.set_label(t); self.podt.set_visible(bool(t))
    def przy_zmianie(self, ident): pass
    def dymek(self, t, **k): x = Adw.Toast(title=t, **k); self.dymki.add_toast(x); return x
