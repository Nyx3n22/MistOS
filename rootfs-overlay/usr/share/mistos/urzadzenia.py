"""Menedzer urzadzen MistOS: wszystko, co jest w komputerze, ze sterownikiem i stanem."""
import re, subprocess, sys, threading
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
import narzedzie, styl
import urzadzenia_dane as D
from tlumaczenia import _
from wspolne import kafelek, na_okno, w_tle, blad

IK = {k: (i, c) for k, _n, i, c in D.DZIALY}; NAZWY = {k: n for k, n, _i, _c in D.DZIALY}
CSS = narzedzie.CSS + '''
.urz .stan-ok { color: #2c9a56; } .urz .stan-brak { color: #e67e34; } .urz .szcz { padding: 4px 18px 16px 62px; } .urz .szcz label { font-size: 13px; } .urz .szcz .et { opacity: .60; } .urz .karta-nv { padding: 16px 18px; } .urz .suma { font-size: 26px; font-weight: 700; letter-spacing: -.5px; }
.urz .kafel-dz { padding: 14px 15px; border-radius: 15px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, .085); box-shadow: none; } .urz .kafel-dz:hover { background: alpha(currentColor, .05); } .urz .kafel-dz .naz { font-weight: 600; font-size: 14px; }
'''
class Okno(narzedzie.OknoNarzedzia):
    def __init__(self, app):
        super().__init__(app, _('Menedżer urządzeń'), 'mistos-urzadzenia', 980, 700, 'urz'); self.spis = []; self.q = ''
        self.szu = Gtk.SearchEntry(placeholder_text=_('Szukaj urządzenia'), width_request=210); self.szu.connect('search-changed', lambda e: (setattr(self, 'q', e.get_text().strip().casefold()), self.rysuj())); od = Gtk.Button(icon_name='view-refresh-symbolic', tooltip_text=_('Sprawdź ponownie'), css_classes=['flat']); od.connect('clicked', lambda _x: self.wczytaj()); self.akcje.append(self.szu); self.akcje.append(od)
        self.dodaj('wszystko', _('Przegląd'), ('view-app-grid-symbolic', 'szary')); self.tresc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_start=22, margin_end=22, margin_top=8, margin_bottom=26); self.przew = Gtk.ScrolledWindow(child=self.tresc, hscrollbar_policy=Gtk.PolicyType.NEVER); self.stos.add_named(self.przew, 'lista')
        kr = Adw.Spinner(width_request=34, height_request=34, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, vexpand=True); self.stos.add_named(kr, 'czeka'); self.stos.set_visible_child_name('czeka'); self.idz('wszystko'); self.wczytaj()
        self.mon = Gio.VolumeMonitor.get(); self.mon.connect('drive-connected', lambda *_x: GLib.timeout_add(900, lambda: self.wczytaj() and False)); self.mon.connect('drive-disconnected', lambda *_x: self.wczytaj())
    def wczytaj(self): threading.Thread(target=lambda: na_okno(self.mam, D.spis()), daemon=True).start()
    def mam(self, l):
        self.spis = l; ile = {k: sum(u.dzial == k for u in l) for k in NAZWY}
        for k, n, i, c in D.DZIALY:
            if ile[k] and k not in self.pozycje: self.dodaj(k, _(n), (i, c), licznik=ile[k])
            elif k in self.pozycje: self.pozycje[k].licz.set_label(str(ile[k])); self.pozycje[k].set_visible(bool(ile[k]))
            if k in self.pozycje: zle = any(u.dzial == k and u.stan == 'brak' for u in l); (self.pozycje[k].licz.add_css_class if zle else self.pozycje[k].licz.remove_css_class)('uwaga')
        self.stopka.set_label(_('Urządzenia: {}').format(len(l))); self.stos.set_visible_child_name('lista'); self.rysuj()
    def przy_zmianie(self, _i): self.spis and self.rysuj(); self.przew and self.przew.get_vadjustment().set_value(0)
    przew = None
    def rysuj(self):
        while (x := self.tresc.get_first_child()): self.tresc.remove(x)
        k = self.obecna; q = self.q
        if q: l = [u for u in self.spis if q in u.nazwa.casefold() or q in u.opis.casefold() or q in u.sterownik.casefold() or any(q in b.casefold() for _a, b in u.szczeg)]; self.lista(l, True); return
        if k == 'wszystko': self.przeglad(); return
        if k == 'grafika' and any('nvidia' in (u.opis + u.nazwa).casefold() for u in self.spis if u.dzial == 'grafika'): self.tresc.append(self.nvidia())
        self.lista([u for u in self.spis if u.dzial == k])
    def przeglad(self):
        zle = [u for u in self.spis if u.stan == 'brak']; b = Gtk.Box(spacing=16, css_classes=['karta', 'karta-nv']); b.append(Gtk.Image(icon_name='dialog-warning-symbolic' if zle else 'object-select-symbolic', pixel_size=38, css_classes=['stan-brak' if zle else 'stan-ok'])); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, spacing=2, hexpand=True)
        v.append(Gtk.Label(label=_('Bez sterownika: {}').format(len(zle)) if zle else _('Wszystkie urządzenia mają sterowniki'), xalign=0, wrap=True, css_classes=['title-3'])); v.append(Gtk.Label(label=_('Część sterowników przychodzi z aktualizacjami systemu.') if zle else _('Sterowniki AMD, Intel i większości sprzętu są już w systemie.'), xalign=0, wrap=True, css_classes=['drobne'])); b.append(v)
        if zle: a = Gtk.Button(label=_('Sprawdź aktualizacje'), valign=Gtk.Align.CENTER, css_classes=['suggested-action']); a.connect('clicked', lambda _x: subprocess.Popen(['mistos-ustawienia', 'aktualizacje'], start_new_session=True)); b.append(a)
        self.tresc.append(b)
        if any('nvidia' in (u.opis + u.nazwa).casefold() for u in self.spis if u.dzial == 'grafika'): self.tresc.append(self.nvidia())
        if zle: self.lista(zle)
        f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=10, row_spacing=10, min_children_per_line=1, max_children_per_line=3)
        for k, n, i, c in D.DZIALY:
            u = [x for x in self.spis if x.dzial == k]
            if not u: continue
            h = Gtk.Box(spacing=12); h.append(kafelek(i, c)); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, hexpand=True, valign=Gtk.Align.CENTER); v.append(Gtk.Label(label=_(n), xalign=0, ellipsize=3, css_classes=['naz'])); v.append(Gtk.Label(label=u[0].nazwa + (f'  +{len(u) - 1}' if len(u) > 1 else ''), xalign=0, ellipsize=3, max_width_chars=22, css_classes=['drobne'])); h.append(v); g = Gtk.Button(child=h, css_classes=['kafel-dz']); g.connect('clicked', lambda _x, k=k: self.idz(k)); f.append(g)
        self.tresc.append(f)
    def lista(self, l, zdzialem=False):
        if not l: self.tresc.append(Adw.StatusPage(icon_name='system-search-symbolic', title=_('Nic nie znaleziono'), css_classes=['compact'])); return
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'])
        for u in sorted(l, key=lambda u: (u.stan == 'ok', u.nazwa.casefold())):
            r = Adw.ExpanderRow(title=GLib.markup_escape_text(u.nazwa), subtitle=GLib.markup_escape_text((_(NAZWY[u.dzial]) + ' · ' if zdzialem else '') + (_('Brak sterownika') if u.stan == 'brak' else u.opis))); r.add_prefix(kafelek(*IK[u.dzial]))
            if u.stan == 'brak': r.add_suffix(Gtk.Image(icon_name='dialog-warning-symbolic', css_classes=['stan-brak']))
            r.connect('notify::expanded', lambda r, _p, u=u: r.get_expanded() and not getattr(r, 'jest', False) and self.szczegoly(r, u)); lb.append(r)
        self.tresc.append(lb)
    def szczegoly(self, r, u):
        r.jest = True; s = Gtk.Grid(column_spacing=22, row_spacing=7, css_classes=['szcz'], margin_top=10); w = [0]
        def wiersz(a, b): s.attach(Gtk.Label(label=a, xalign=0, valign=Gtk.Align.START, css_classes=['et']), 0, w[0], 1, 1); s.attach(Gtk.Label(label=b, xalign=0, wrap=True, wrap_mode=2, selectable=True, hexpand=True), 1, w[0], 1, 1); w[0] += 1
        for a, b in u.szczeg: wiersz(a, b)
        g = Gtk.Box(spacing=8, margin_top=8)
        def sieciowo(_x): Gio.AppInfo.launch_default_for_uri('https://duckduckgo.com/?q=' + GLib.uri_escape_string(f'{u.nazwa} linux driver', None, False), None)
        for t, ik, f in ((_('Szukaj w internecie'), 'web-browser-symbolic', sieciowo), (_('Kopiuj szczegóły'), 'edit-copy-symbolic', lambda _x: (self.get_clipboard().set(u.nazwa + '\n' + '\n'.join(f'{a}: {b}' for a, b in u.szczeg)), self.dymek(_('Skopiowano'))))): b = Gtk.Button(child=Adw.ButtonContent(icon_name=ik, label=t)); b.connect('clicked', f); g.append(b)
        def gotowe(m): [wiersz(a, b) for a, b in m]; s.attach(g, 0, w[0], 2, 1)
        if u.sterownik: threading.Thread(target=lambda: na_okno(gotowe, D.modul(u.sterownik)), daemon=True).start()
        else: gotowe([])
        r.add_row(Adw.PreferencesRow(activatable=False, child=s))
    def nvidia(self):
        """Karta NVIDIA: jeden przycisk instaluje sterownik producenta."""
        import os; ma = os.path.exists('/proc/driver/nvidia/version'); b = Gtk.Box(spacing=16, css_classes=['karta', 'karta-nv']); b.append(kafelek('video-display-symbolic', 'zielony')); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, spacing=2, hexpand=True); t = Gtk.Label(label=_('Sterownik NVIDIA działa') if ma else _('Zainstaluj sterownik NVIDIA'), xalign=0, css_classes=['title-4']); o = Gtk.Label(label=(re.search(r'(\d+\.\d+[\d.]*)', D.czytaj('/proc/driver/nvidia/version')) or ['', ''])[1] if ma else _('Poprawia wydajność w grach. Potrzebny jest internet i ponowne uruchomienie.'), xalign=0, wrap=True, css_classes=['drobne']); v.append(t); v.append(o); b.append(v)
        if ma: return b
        g = Gtk.Button(label=_('Zainstaluj'), valign=Gtk.Align.CENTER, css_classes=['suggested-action'], sensitive=not os.path.exists('/cdrom/casper')); b.append(g); g.get_sensitive() or o.set_label(_('Najpierw zainstaluj MistOS na dysku'))
        def klik(_x):
            g.set_sensitive(False); o.set_label(_('Instaluję, to potrwa kilka minut…'))
            def koniec(ok, log): o.set_label(_('Gotowe. Uruchom komputer ponownie') if ok else _('Nie udało się zainstalować')); g.set_sensitive(not ok); ok or blad(self, _('Nie udało się zainstalować'), log or _('Przerwano.'))
            w_tle([['pkexec', '/usr/sbin/mistos-nvidia']], koniec)
        g.connect('clicked', klik); return b

def main():
    a = Adw.Application(application_id='pl.mistos.urzadzenia', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    def start(a, cl): o = a.get_active_window() or Okno(a); o.cel = (cl.get_arguments()[1:] or [''])[0]; o.cel and o.idz(o.cel); o.present(); return 0
    a.connect('startup', lambda a: styl.zaloz(a, CSS)); a.connect('command-line', start); return a.run(sys.argv)
if __name__ == '__main__': sys.exit(main())
