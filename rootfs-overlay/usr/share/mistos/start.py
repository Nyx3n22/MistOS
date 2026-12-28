"""Uruchamia modul MistOS z gotowego kodu bajtowego. Plik podany wprost Python kompiluje za kazdym razem od nowa, modul nie."""
import os, runpy, sys
sys.path.insert(0, '/usr/share/mistos'); nazwa = sys.argv.pop(1); sys.argv[0] = f'/usr/share/mistos/{nazwa}.py'
# Czcionke, ikony i kolory czytamy prosto z ustawien systemu. Przez portal okno otwarte zaraz po zalogowaniu czekalo na niego do 25 s, a potem i tak mialo domyslny wyglad.
if 'GDK_DEBUG' not in os.environ and nazwa not in ('skyfold', 'rozmowy'):
    os.environ.update(GDK_DEBUG='no-portals', ADW_DISABLE_PORTAL='1')
    import gi
    gi.require_version('Gtk', '4.0')
    from gi.repository import Gtk
    Gtk.init_check(); del os.environ['GDK_DEBUG']   # zeby nie dostaly tego programy uruchamiane stad (Flatpak potrzebuje portalu); ADW_... usuwa styl.zaloz
runpy.run_module(nazwa, run_name='__main__', alter_sys=False)
