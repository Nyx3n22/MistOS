"""Uruchamia modul MistOS z gotowego kodu bajtowego. Plik podany wprost Python kompiluje za kazdym razem od nowa, modul nie."""
import os, runpy, sys, types
sys.path.insert(0, '/usr/share/mistos'); nazwa = sys.argv.pop(1); sys.argv[0] = f'/usr/share/mistos/{nazwa}.py'
# PyGObject wczytuje przy starcie caly asyncio (ok. 60 ms procesora na kazdy program), a tutaj nikt go nie uzywa. Podstawiamy puste zamienniki tylko na czas wczytywania.
class _Pusty:
    def __init__(self, *_a): pass
    def __enter__(self): return self
    def __exit__(self, *_a): return False
    def running(self, *_a): return self
SKROT = 'MISTOS_BEZ_SKROTU' not in os.environ
if SKROT:
    a, o = types.ModuleType('asyncio'), types.ModuleType('gi._ossighelper')
    a.InvalidStateError = type('InvalidStateError', (Exception,), {}); a.CancelledError = type('CancelledError', (BaseException,), {}); a._get_running_loop = a.get_running_loop = lambda: None
    o.register_sigint_fallback = o.get_event_loop = _Pusty; sys.modules.update({'asyncio': a, 'gi._ossighelper': o})
def wczytaj():
    import gi
    sys.modules.pop('asyncio') if SKROT else None   # kto naprawde potrzebuje asyncio, dostanie prawdziwe
    gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
    from gi.repository import Gtk
    return Gtk
# Ciezkie moduly (siec, archiwa) wczytaja sie dopiero przy pierwszym uzyciu, a nie przy otwieraniu okna
def leniwie(*nazwy):
    from importlib.util import LazyLoader, find_spec, module_from_spec
    for n in nazwy:
        if n in sys.modules or not (s := find_spec(n)): continue
        s.loader = LazyLoader(s.loader); m = sys.modules[n] = module_from_spec(s); s.loader.exec_module(m); r, _k, d = n.rpartition('.')
        if r: setattr(sys.modules[r], d, m)
leniwie('zipfile', 'tarfile', 'plistlib', 'http.client', 'urllib.request')
# Czcionke, ikony i kolory czytamy prosto z ustawien systemu. Przez portal okno otwarte zaraz po zalogowaniu czekalo na niego do 25 s, a potem i tak mialo domyslny wyglad.
if 'GDK_DEBUG' not in os.environ and nazwa not in ('skyfold', 'rozmowy'):
    os.environ.update(GDK_DEBUG='no-portals', ADW_DISABLE_PORTAL='1')
    try: Gtk = wczytaj()
    except Exception as e:   # nowsze PyGObject moze chciec wiecej: wtedy zwykle, wolniejsze wczytanie
        if not SKROT: raise
        print('start:', e, file=sys.stderr); os.environ['MISTOS_BEZ_SKROTU'] = '1'; os.execv(sys.executable, [sys.executable, '/usr/share/mistos/start.py', nazwa, *sys.argv[1:]])
    Gtk.init_check(); del os.environ['GDK_DEBUG']   # zeby nie dostaly tego programy uruchamiane stad (Flatpak potrzebuje portalu); ADW_... usuwa styl.zaloz
elif SKROT: import gi; sys.modules.pop('asyncio')
# Alt+F4 ma zamykac okno takze wtedy, gdy jest w nim otwarte menu (menu przejmuje klawisze i skrot nie dociera do pulpitu)
def pilnuj_menu():
    from gi.repository import Adw, Gdk, GLib, GObject, Gtk; M = Gdk.ModifierType; INNE = M.CONTROL_MASK | M.SHIFT_MASK | M.SUPER_MASK
    def klawisz(k, kod, _s, st):
        if kod != Gdk.KEY_F4 or not st & M.ALT_MASK or st & INNE: return False
        m = k.get_widget(); w = m.get_root(); m.popdown(); GLib.idle_add(lambda: w is not None and w.close() and False); return True
    def skroty(w):   # GTK pisze "Shift+Ctrl+T", a wszedzie indziej jest "Ctrl+Shift+T"
        d = w.get_first_child()
        while d:
            if isinstance(d, Gtk.Label):
                if d.get_label().startswith('Shift+Ctrl+'): d.set_label('Ctrl+Shift+' + d.get_label()[11:])
            else: skroty(d)
            d = d.get_next_sibling()
    def pokazane(m):
        if isinstance(m, Gtk.Popover) and not getattr(m, '_altf4', None): m._altf4 = k = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); k.connect('key-pressed', klawisz); m.add_controller(k)
        if isinstance(m, Gtk.PopoverMenu): skroty(m)
        return True
    def koniec(p):   # Esc w polu szukania okienka: najpierw czysci wpisany tekst, potem zamyka okienko
        d = p.get_ancestor(Adw.Dialog)
        if d: p.set_text('') if p.get_text() else GLib.idle_add(lambda: d.close() and False)
        return True
    Gtk.Widget.find_property('visible'); GObject.add_emission_hook(Gtk.Widget, 'show', pokazane); Gtk.SearchEntry.find_property('visible'); GObject.add_emission_hook(Gtk.SearchEntry, 'stop-search', koniec)
if nazwa not in ('skyfold', 'rozmowy'):
    try: pilnuj_menu()
    except Exception as e: print('start:', e, file=sys.stderr)   # to tylko wygoda: program ma sie otworzyc mimo to
runpy.run_module(nazwa, run_name='__main__', alter_sys=False)
