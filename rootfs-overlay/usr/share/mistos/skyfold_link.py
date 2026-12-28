"""Male okno z linkiem do pliku w Skyfold."""
import os, sys, threading
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gtk
import skyfold
import styl
from tlumaczenia import _
from wspolne import na_okno
def main(p):
    app = Adw.Application(application_id='pl.mistos.skyfold.link')
    def start(a):
        styl.zaloz(a, ''); o = Adw.ApplicationWindow(application=a, title=_('Udostępnij'), default_width=440, resizable=False); o.add_css_class('mist'); s = Adw.StatusPage(icon_name='mistos-skyfold', title=os.path.basename(p), description=_('Tworzę link…'), child=Adw.Spinner(width_request=32, height_request=32)); w = Adw.ToolbarView(content=s); w.add_top_bar(Adw.HeaderBar(show_title=False)); o.set_content(w); o.present()
        def gotowe(l):
            s.set_description(_('Każdy, kto ma ten link, może otworzyć plik.')); e = Gtk.Entry(text=l, editable=False); b = Gtk.Button(label=_('Kopiuj link'), halign=Gtk.Align.CENTER, css_classes=['pill', 'suggested-action']); b.connect('clicked', lambda _x: (o.get_clipboard().set(l), b.set_label(_('Skopiowano')))); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); v.append(e); v.append(b); s.set_child(v)
        def praca():
            try: na_okno(gotowe, skyfold.link(p))
            except skyfold.Klopot as e: na_okno(lambda e=str(e): (s.set_child(None), s.set_description(e)) and False)
        threading.Thread(target=praca, daemon=True).start()
    app.connect('activate', start); app.run([])
