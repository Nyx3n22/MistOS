"""Portal wyboru plikow: programy spoza MistOS (Discord, przegladarki, Steam, Flatpak) dostaja to samo okno co programy systemu.
Startuje na zadanie przez D-Bus i konczy sie sam po minucie bez pracy."""
import os, sys
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gio, GLib, Gtk
try: gi.require_version('GdkWayland', '4.0'); from gi.repository import GdkWayland   # bez niego okno wyboru nie zna metody set_transient_for_exported
except (ValueError, ImportError): pass
import styl
import wybor

NAZWA = 'org.freedesktop.impl.portal.desktop.mistos'; SCIEZKA = '/org/freedesktop/portal/desktop'
M = lambda n: f'<method name="{n}"><arg type="o" name="handle" direction="in"/><arg type="s" name="app_id" direction="in"/><arg type="s" name="parent_window" direction="in"/><arg type="s" name="title" direction="in"/><arg type="a{{sv}}" name="options" direction="in"/><arg type="u" name="response" direction="out"/><arg type="a{{sv}}" name="results" direction="out"/></method>'
XML = f'<node><interface name="org.freedesktop.impl.portal.FileChooser">{M("OpenFile")}{M("SaveFile")}{M("SaveFiles")}</interface><interface name="org.freedesktop.impl.portal.Request"><method name="Close"/></interface></node>'
def napis(b): return bytes(b).rstrip(b'\0').decode('utf-8', 'surrogateescape')
def filtr(f):
    n, reg = f; w = Gtk.FileFilter(name=n)
    for typ, t in reg: w.add_mime_type(t) if typ else w.add_pattern(t)
    w.zrodlo = f; return w

class Portal(Adw.Application):
    def __init__(self): super().__init__(application_id='pl.mistos.wybor', flags=Gio.ApplicationFlags.NON_UNIQUE); self.okna = 0; self.sen = 0
    def do_startup(self): Adw.Application.do_startup(self); styl.zaloz(self); self.hold(); self.uspij()
    def do_activate(self): pass
    def uspij(self):
        if self.sen: GLib.source_remove(self.sen); self.sen = 0
        if not self.okna: self.sen = GLib.timeout_add_seconds(60, lambda: self.quit() and False)
    def wolanie(self, c, _n, _s, _i, metoda, arg, wyw):
        uchwyt, prog, rodzic, tytul, o = arg.unpack(); surowe = arg.get_child_value(4); self.okna += 1; self.uspij(); stan = {}; info = Gio.DBusNodeInfo.new_for_xml(XML)
        def oddaj(kod, wynik):
            if stan.get('po'): return
            stan['po'] = True; self.okna -= 1; self.uspij(); stan.get('rej') and c.unregister_object(stan['rej']); wyw.return_value(GLib.Variant('(ua{sv})', (kod, wynik)))
        try:
            fl = [filtr(f) for f in o.get('filters', [])]; dom = o.get('current_filter'); d = next((f for f in fl if dom and f.zrodlo == dom), None) or (filtr(dom) if dom else None)
            tryb = {'OpenFile': ('foldery' if o.get('multiple') else 'folder') if o.get('directory') else 'pliki' if o.get('multiple') else 'plik', 'SaveFile': 'zapis', 'SaveFiles': 'folder'}[metoda]; plik = napis(o['current_file']) if o.get('current_file') else ''; kat = napis(o['current_folder']) if o.get('current_folder') else os.path.dirname(plik)
            def koniec(w):
                if not w: oddaj(1, {}); return
                if metoda == 'SaveFiles':   # program podaje nazwy, uzytkownik tylko folder; istniejacych plikow nie nadpisujemy
                    u = []
                    for n in o.get('files', []):
                        n = os.path.basename(napis(n)); k, r = os.path.splitext(n); i = 1
                        while w[0].get_child(n).query_exists(None) or w[0].get_child(n).get_uri() in u: n = f'{k} ({i}){r}'; i += 1
                        u.append(w[0].get_child(n).get_uri())
                else: u = [f.get_uri() for f in w]
                r = {'uris': GLib.Variant('as', u), 'choices': GLib.Variant('a(ss)', okno.wynik_wyborow)}
                if metoda == 'OpenFile': r['writable'] = GLib.Variant('b', True)
                if okno.filtr: r['current_filter'] = GLib.Variant('(sa(us))', okno.filtr.zrodlo)
                oddaj(0, r)
            okno = wybor.Okno(tryb, tytul, koniec, None, fl, d, Gio.File.new_for_path(kat) if kat else None, o.get('current_name') or os.path.basename(plik), o.get('accept_label'), [tuple(x) for x in o.get('choices', [])]); okno.set_application(self); okno.set_modal(o.get('modal', True))
            stan['rej'] = c.register_object(uchwyt, info.lookup_interface('org.freedesktop.impl.portal.Request'), lambda *a: (a[-1].return_value(None), okno.close()), None, None); okno.connect('realize', lambda w: self.przypnij(w, rodzic)); okno.present()
        except Exception as e: print('wybor_portal:', repr(e), file=sys.stderr, flush=True); oddaj(2, {})
    @staticmethod
    def przypnij(w, rodzic):
        """Okno wyboru trzyma sie okna programu, ktory o nie poprosil."""
        typ, _x, id_ = rodzic.partition(':'); s = w.get_surface()
        if typ == 'wayland' and id_ and hasattr(s, 'set_transient_for_exported'): s.set_transient_for_exported(id_)

def main():
    a = Portal()
    def jest(c, _n): c.register_object(SCIEZKA, Gio.DBusNodeInfo.new_for_xml(XML).lookup_interface('org.freedesktop.impl.portal.FileChooser'), a.wolanie, None, None)
    Gio.bus_own_name(Gio.BusType.SESSION, NAZWA, Gio.BusNameOwnerFlags.NONE, jest, None, lambda *_x: a.quit()); return a.run([])
if __name__ == '__main__': sys.exit(main())
