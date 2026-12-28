"""Kosz MistOS: usuniete pliki z podgladem, przywracanie w jedno klikniecie i oproznianie."""
import subprocess, sys, threading, time
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango
import narzedzie, styl
from tlumaczenia import _
from wspolne import blad, na_okno

ATR = 'standard::name,standard::display-name,standard::icon,standard::size,standard::type,standard::content-type,trash::orig-path,trash::deletion-date,thumbnail::path,standard::target-uri'
CSS = narzedzie.CSS + '''
.kosz gridview { background: none; padding: 4px 16px 20px; } .kosz gridview > child { border-radius: 14px; padding: 8px 6px; margin: 2px; } .kosz gridview > child:hover { background: alpha(currentColor, .055); } .kosz gridview > child:selected { background: alpha(var(--accent-bg-color), .15); box-shadow: inset 0 0 0 1.5px var(--accent-bg-color); color: inherit; }
.kosz .naz { font-size: 13.5px; font-weight: 500; } .kosz .kiedy { font-size: 13px; opacity: .58; } .kosz .min { border-radius: 9px; } .kosz .dolny { margin: 0 22px 18px; padding: 12px 14px 12px 18px; }
'''
class Rzecz(GObject.Object):
    def __init__(self, i):
        super().__init__(); self.f = Gio.File.new_for_uri('trash:///').get_child(i.get_name()); self.nazwa = i.get_display_name(); self.ikona = i.get_icon(); self.kat = i.get_file_type() == Gio.FileType.DIRECTORY; self.roz = i.get_size() if not self.kat else 0; self.typ = i.get_content_type() or ''; self.skad = i.get_attribute_byte_string('trash::orig-path') or ''; self.cel = i.get_attribute_string('standard::target-uri')
        d = i.get_deletion_date(); self.kiedy = d.to_unix() if d else 0; self.min = i.get_attribute_byte_string('thumbnail::path'); self.obraz = None
def kiedy(t):
    if not t: return ''
    d = GLib.DateTime.new_from_unix_local(t); n = GLib.DateTime.new_now_local(); r = (GLib.Date.new_dmy(n.get_day_of_month(), GLib.DateMonth(n.get_month()), n.get_year()).get_julian() - GLib.Date.new_dmy(d.get_day_of_month(), GLib.DateMonth(d.get_month()), d.get_year()).get_julian())
    return _('dziś, {}').format(d.format('%H:%M')) if r == 0 else _('wczoraj, {}').format(d.format('%H:%M')) if r == 1 else d.format('%-d %B')

class Okno(narzedzie.OknoNarzedzia):
    def __init__(self, app):
        super().__init__(app, _('Kosz'), 'mistos-kosz', 900, 640, 'kosz'); self.wsz = []; self.q = ''; K = Gio.File.new_for_uri('trash:///')
        self.szu = Gtk.SearchEntry(placeholder_text=_('Szukaj w koszu'), width_request=190); self.szu.connect('search-changed', lambda e: (setattr(self, 'q', e.get_text().strip().casefold()), self.uloz())); self.b_op = Gtk.Button(child=Adw.ButtonContent(icon_name='user-trash-symbolic', label=_('Opróżnij')), css_classes=['destructive-action'], sensitive=False); self.b_op.connect('clicked', lambda _x: self.oproznij()); self.akcje.append(self.szu); self.akcje.append(self.b_op)
        self.model = Gio.ListStore(item_type=Rzecz); self.wyb = Gtk.MultiSelection(model=self.model); self.wyb.connect('selection-changed', lambda *_x: self.stan()); f = Gtk.SignalListItemFactory()
        def zaloz(_f, li):
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, width_request=112); v.im = Gtk.Image(pixel_size=64, height_request=68, css_classes=['min']); v.n = Gtk.Label(wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, lines=2, ellipsize=Pango.EllipsizeMode.END, justify=Gtk.Justification.CENTER, max_width_chars=14, css_classes=['naz']); v.k = Gtk.Label(css_classes=['kiedy'], ellipsize=Pango.EllipsizeMode.END); [v.append(x) for x in (v.im, v.n, v.k)]; li.set_child(v)
            g = Gtk.GestureClick(button=3); g.connect('pressed', lambda _g, _n, x, y: self.menu(v, li, x, y)); v.add_controller(g)
        def wiaz(_f, li):
            r, v = li.get_item(), li.get_child(); v.n.set_label(r.nazwa); v.k.set_label(kiedy(r.kiedy)); v.set_tooltip_text(r.skad); v.im.set_from_gicon(r.ikona)
            if r.obraz: v.im.set_from_paintable(r.obraz)
            elif r.min or r.typ.startswith('image/'): threading.Thread(target=self.miniatura, args=(r, v), daemon=True).start()
        f.connect('setup', zaloz); f.connect('bind', wiaz); self.siatka = Gtk.GridView(model=self.wyb, factory=f, max_columns=12, min_columns=2, enable_rubberband=True); self.siatka.connect('activate', lambda _s, n: self.szczegoly(self.model.get_item(n)))
        for i, t, ik in (('wszystko', _('Wszystko'), ('user-trash-symbolic', 'szary')), ('dzis', _('Dzisiaj'), ('document-open-recent-symbolic', 'niebieski')), ('zdjecia', _('Zdjęcia i filmy'), ('image-x-generic-symbolic', 'roz')), ('dokumenty', _('Dokumenty'), ('x-office-document-symbolic', 'pomarancz')), ('foldery', _('Foldery'), ('folder-symbolic', 'morski')), ('inne', _('Pozostałe'), ('package-x-generic-symbolic', 'fiolet'))): self.dodaj(i, t, ik, licznik=0)
        self.pusto = Adw.StatusPage(icon_name='mistos-kosz', title=_('Kosz jest pusty'), description=_('Usunięte pliki trafią tutaj. Przywrócisz je jednym kliknięciem.')); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(Gtk.ScrolledWindow(child=self.siatka, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        d = self.dolny = Gtk.Box(spacing=10, css_classes=['karta', 'dolny'], visible=False); self.l_wyb = Gtk.Label(xalign=0, hexpand=True, ellipsize=3); d.append(self.l_wyb)
        for t, kl, fn in ((_('Usuń na zawsze'), ['flat'], lambda: self.usun(self.wybrane())), (_('Przywróć'), ['suggested-action'], lambda: self.przywroc(self.wybrane()))): b = Gtk.Button(label=t, css_classes=kl); b.connect('clicked', lambda _x, fn=fn: fn()); d.append(b)
        v.append(d); self.stos.add_named(v, 'lista'); self.stos.add_named(self.pusto, 'pusto'); k = Gtk.EventControllerKey(); k.connect('key-pressed', self.klawisz); self.add_controller(k); self.idz('wszystko')
        self.mon = K.monitor_directory(Gio.FileMonitorFlags.NONE, None); self.t = 0; self.mon.connect('changed', lambda *_x: self.pozniej()); self.wczytaj()
    def pozniej(self):
        if not self.t: self.t = GLib.timeout_add(250, lambda: (setattr(self, 't', 0), self.wczytaj()) and False)
    def wczytaj(self):
        def praca():
            w = []
            try:
                e = Gio.File.new_for_uri('trash:///').enumerate_children(ATR, Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, None)
                while (i := e.next_file(None)): w.append(Rzecz(i))
            except GLib.Error as x: print('kosz:', x.message, file=sys.stderr)
            na_okno(self.mam, sorted(w, key=lambda r: -r.kiedy))
        threading.Thread(target=praca, daemon=True).start()
    @staticmethod
    def w_dziale(r, d):
        zd = r.typ.startswith(('image/', 'video/')); dok = r.typ.startswith('text/') or any(x in r.typ for x in ('document', 'pdf', 'msword', 'spreadsheet', 'presentation', 'officedocument'))
        return {'wszystko': True, 'dzis': time.time() - r.kiedy < 86400 and GLib.DateTime.new_from_unix_local(r.kiedy or 1).get_day_of_year() == GLib.DateTime.new_now_local().get_day_of_year(), 'zdjecia': zd, 'dokumenty': dok, 'foldery': r.kat, 'inne': not (zd or dok or r.kat)}[d]
    def mam(self, w):
        self.wsz = w; self.b_op.set_sensitive(bool(w))
        for d, r in self.pozycje.items(): n = sum(self.w_dziale(x, d) for x in w); r.licz.set_label(str(n) if n else ''); d == 'wszystko' or r.set_visible(bool(n))
        self.stopka.set_label(_('Zajmuje {}').format(GLib.format_size(sum(r.roz for r in w))) if w else ''); self.uloz()
    def przy_zmianie(self, _i): self.uloz() if hasattr(self, 'dolny') else None
    def uloz(self):
        w = [r for r in self.wsz if self.w_dziale(r, self.obecna) and (not self.q or self.q in r.nazwa.casefold() or self.q in r.skad.casefold())]; self.model.splice(0, self.model.get_n_items(), w); self.stos.set_visible_child_name('lista' if w or self.q else 'pusto'); self.stan()
    def wybrane(self): b = self.wyb.get_selection(); return [self.model.get_item(b.get_nth(n)) for n in range(b.get_size())]
    def stan(self): w = self.wybrane(); self.dolny.set_visible(bool(w)); self.l_wyb.set_label(w[0].nazwa if len(w) == 1 else _('Zaznaczono: {}').format(len(w)))
    def miniatura(self, r, v):
        try: p = GdkPixbuf.Pixbuf.new_from_file_at_scale(r.min, 128, 128, True) if r.min else GdkPixbuf.Pixbuf.new_from_stream_at_scale(r.f.read(None), 128, 128, True, None)
        except GLib.Error: return
        r.obraz = Gdk.Texture.new_for_pixbuf(p); na_okno(lambda: v.n.get_label() == r.nazwa and v.im.set_from_paintable(r.obraz) and False)
    def menu(self, v, li, x, y):
        n = li.get_position()
        if not self.wyb.is_selected(n): self.wyb.select_item(n, True)
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); p = Gtk.Popover(child=b, has_arrow=False, halign=Gtk.Align.START, css_classes=['menu']); w = self.wybrane()
        for t, f in ((_('Przywróć'), lambda: self.przywroc(w)), (_('Przywróć do folderu Pobrane'), lambda: self.przywroc(w, True)), (_('Szczegóły'), lambda: self.szczegoly(w[0])), (_('Usuń na zawsze'), lambda: self.usun(w))): g = Gtk.Button(css_classes=['flat'], child=Gtk.Label(label=t, xalign=0)); g.connect('clicked', lambda _g, f=f: (p.popdown(), f())); b.append(g)
        p.set_parent(v); r = Gdk.Rectangle(); r.x, r.y, r.width, r.height = int(x), int(y), 1, 1; p.set_pointing_to(r); p.connect('closed', lambda _x: GLib.idle_add(lambda: p.unparent() and False)); p.popup()
    def szczegoly(self, r):
        d = Adw.AlertDialog(heading=r.nazwa, body='\n'.join(x for x in (_('Było w: {}').format(r.skad), _('Usunięto: {}').format(kiedy(r.kiedy)), '' if r.kat else GLib.format_size(r.roz)) if x)); d.add_response('nie', _('Zamknij')); d.add_response('tak', _('Przywróć')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.connect('response', lambda _d, o: o == 'tak' and self.przywroc([r])); d.present(self)
    def przywroc(self, w, pobrane=False):
        if not w: return
        def praca():
            ile, zle = 0, ''
            for r in w:
                kat = Gio.File.new_for_path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or GLib.get_home_dir()); cel = kat.get_child(r.nazwa) if pobrane or not r.skad else Gio.File.new_for_path(r.skad)
                try:
                    if (k := cel.get_parent()) and not k.query_exists(None): k.make_directory_with_parents(None)
                    baza, n = cel, 2
                    while cel.query_exists(None): a, kr, b = baza.get_basename().rpartition('.'); cel = baza.get_parent().get_child(f'{a} ({n}).{b}' if kr and a else f'{baza.get_basename()} ({n})'); n += 1
                    r.f.move(cel, Gio.FileCopyFlags.NOFOLLOW_SYMLINKS, None, None, None); ile += 1; ost = cel
                except GLib.Error as e: zle = e.message
            def po():
                if zle: blad(self, _('Nie udało się przywrócić'), zle)
                if ile: t = self.dymek(_('Przywrócono: {}').format(w[0].nazwa if ile == 1 else ile), button_label=_('Pokaż')); t.connect('button-clicked', lambda _t: Gio.bus_get_sync(Gio.BusType.SESSION).call('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1', 'org.freedesktop.FileManager1', 'ShowItems', GLib.Variant('(ass)', ([ost.get_uri()], '')), None, 0, -1, None, None))
                self.wczytaj()
            na_okno(po)
        threading.Thread(target=praca, daemon=True).start()
    def pytaj(self, t, o, napis, f):
        d = Adw.AlertDialog(heading=t, body=o); d.add_response('nie', _('Anuluj')); d.add_response('tak', napis); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE); d.set_close_response('nie'); d.connect('response', lambda _d, r: r == 'tak' and f()); d.present(self)
    def usun(self, w):
        def praca():
            zle = ''
            for r in w:
                try: r.f.delete(None)   # kosz sam usuwa zawartosc folderow
                except GLib.Error as e: zle = e.message
            na_okno(lambda: (zle and blad(self, _('Nie udało się usunąć'), zle), self.wczytaj()) and False)
        if w: self.pytaj(_('Usunąć „{}” na zawsze?').format(w[0].nazwa) if len(w) == 1 else _('Usunąć na zawsze? Zaznaczono: {}').format(len(w)), _('Tego nie da się cofnąć.'), _('Usuń'), lambda: threading.Thread(target=praca, daemon=True).start())
    def oproznij(self): self.pytaj(_('Opróżnić kosz?'), _('Pliki w koszu: {}. Tego nie da się cofnąć.').format(len(self.wsz)), _('Opróżnij'), lambda: Gio.Subprocess.new(['gio', 'trash', '--empty'], Gio.SubprocessFlags.STDERR_SILENCE).wait_async(None, lambda *_x: self.wczytaj()))
    def klawisz(self, _c, kod, _s, st):
        n = Gdk.keyval_name(kod) or ''
        if self.szu.has_focus() or self.szu.get_focus_child(): return False
        if n == 'Delete' and self.wybrane(): self.usun(self.wybrane()); return True
        if n == 'a' and st & Gdk.ModifierType.CONTROL_MASK: self.wyb.select_all(); return True
        if n == 'f' and st & Gdk.ModifierType.CONTROL_MASK: self.szu.grab_focus(); return True
        return False

def main():
    a = Adw.Application(application_id='pl.mistos.kosz', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    def start(a, cl): o = a.get_active_window() or Okno(a); o.present(); return 0
    a.connect('startup', lambda a: styl.zaloz(a, CSS)); a.connect('command-line', start); return a.run(sys.argv)
if __name__ == '__main__': sys.exit(main())
