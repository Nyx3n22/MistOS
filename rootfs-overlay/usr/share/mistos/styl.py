"""Wspolny wyglad aplikacji MistOS: biel, szarosci i czern, wyroznienie z Ustawien. Dziala z jasnym i ciemnym motywem."""
import os
import ustawienia as U

BAZA = '''
@keyframes wjazd { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
@keyframes wskok { from { opacity: 0; transform: scale(.7); } to { opacity: 1; transform: none; } }
@keyframes unosi { 0%, 100% { transform: translateY(-3px); } 50% { transform: translateY(4px); } }
@keyframes puls { 0%, 100% { opacity: 1; } 50% { opacity: .45; } }
@keyframes flaga { 0%, 100% { transform: rotate(0); } 25% { transform: rotate(-8deg); } 75% { transform: rotate(7deg); } }
window.mist { border-radius: 14px; }
.mist headerbar { background: transparent; box-shadow: none; min-height: 46px; }
.mist .sidebar-pane { background: var(--sidebar-bg-color); }
.mist .strona-tytul { font-size: 27px; font-weight: 700; letter-spacing: -.4px; }
.mist .znak-stanu { -gtk-icon-size: 44px; } .fg-niebieski { color: #4b91ea; } .fg-zielony { color: #41b56b; } .fg-pomarancz { color: #ee8a42; } .fg-czerwony { color: #e25c64; } .fg-zolty { color: #dcab2a; } .fg-fiolet { color: #9a70e2; } .fg-szary { color: alpha(currentColor, .6); }
.mist button.wroc { min-width: 36px; min-height: 36px; margin-left: -6px; } .mist .strona-opis { font-size: 14px; color: alpha(currentColor, .62); }
.mist button.zakladka { border-radius: 99px; padding: 6px 14px; min-height: 22px; font-weight: 500; font-size: 13.5px; background: alpha(currentColor, .06); color: var(--window-fg-color); box-shadow: none; transition: background-color 160ms ease, color 160ms ease; }
.mist button.zakladka:hover { background: alpha(currentColor, .11); }
.mist button.zakladka:checked { background: var(--accent-bg-color); color: var(--accent-fg-color); font-weight: 600; }
.mist preferencesgroup { animation: wjazd 240ms ease-out both; }
.mist preferencesgroup > box > box label.heading { font-weight: 600; font-size: 15px; }
.mist .boxed-list, .mist list.boxed-list { border-radius: 14px; box-shadow: none; border: 1px solid alpha(currentColor, .09); }
.mist .boxed-list > row:first-child { border-top-left-radius: 13px; border-top-right-radius: 13px; } .mist .boxed-list > row:last-child { border-bottom-left-radius: 13px; border-bottom-right-radius: 13px; }
.mist row .title { font-weight: 500; }
.kafelek { min-width: 30px; min-height: 30px; border-radius: 8px; color: #fff; } .kafelek.sredni { border-radius: 14px; } .kafelek.duzy { border-radius: 26px; }
.maly .kafelek, .kafelek.maly { min-width: 24px; min-height: 24px; border-radius: 7px; }
.bg-morski { background: #2f9e9b; } .bg-niebieski { background: #3b82e0; } .bg-fiolet { background: #8659d6; } .bg-roz { background: #d6568f; } .bg-pomarancz { background: #e67e34; } .bg-zielony { background: #37a35d; } .bg-czerwony { background: #d94a52; } .bg-zolty { background: #d3a019; } .bg-szary { background: #74777e; }
.mist button { transition: background-color 160ms ease, box-shadow 160ms ease, opacity 160ms ease; }
.mist button.pill { font-weight: 600; } .mist button.suggested-action { font-weight: 600; }
.mist .navigation-sidebar { background: transparent; padding: 4px 8px 12px; } .mist .navigation-sidebar > row { border-radius: 9px; margin: 1px 0; padding: 0 8px; min-height: 36px; }
.mist .navigation-sidebar > row label { font-weight: 500; } .mist .navigation-sidebar > row:hover { background: alpha(currentColor, .06); }
.mist .navigation-sidebar > row:selected { background: alpha(currentColor, .11); } .mist .navigation-sidebar > row:selected label { font-weight: 600; }
.mist .dzial-boczny { font-size: 13px; font-weight: 600; color: alpha(currentColor, .55); padding: 14px 10px 4px; }
.mist button.uklad { padding: 9px 9px 11px; border-radius: 16px; } .mist button.uklad:not(:checked) label.heading { color: var(--window-fg-color); }
.uklad:hover { background: alpha(currentColor, .06); } .uklad:checked { box-shadow: 0 0 0 2px var(--accent-bg-color); background: alpha(currentColor, .05); } .mist button.uklad:checked label { font-weight: 600; }
.mist button.kolor { min-width: 32px; min-height: 32px; padding: 0; border-radius: 99px; box-shadow: inset 0 0 0 1px alpha(currentColor, .16); } .mist button.kolor:checked { box-shadow: 0 0 0 3px var(--window-bg-color), 0 0 0 5px var(--window-fg-color); }
.mist button.wlasny-kolor { background-image: conic-gradient(#ff5f57, #ffbd2e, #28c840, #3584e4, #9b5cff, #ff4fa3, #ff5f57); }
.kolor-mono { background-image: linear-gradient(115deg, #1d1d1f 50%, #f5f5f7 50%); }
.mist button.tapeta { padding: 0; border-radius: 12px; } .tapeta:hover { opacity: .88; } .tapeta:checked { box-shadow: 0 0 0 3px var(--window-bg-color), 0 0 0 5px var(--accent-bg-color); } .tapeta picture { border-radius: 12px; }
.mist button.motyw { padding: 5px 5px 9px; background: transparent; border-radius: 16px; } .mist button.motyw:checked { box-shadow: 0 0 0 2px var(--accent-bg-color); } .mist button.motyw label.heading { font-size: 13.5px; font-weight: 500; color: var(--window-fg-color); } .mist button.motyw:checked label.heading { font-weight: 700; } .motyw-tlo { border-radius: 12px; }
.motyw-okno { min-width: 84px; min-height: 46px; border-radius: 7px; box-shadow: 0 3px 10px rgba(0,0,0,.28); } .motyw-okno.ciemne { background: #262628; } .motyw-okno.jasne { background: #ffffff; }
.motyw-kolor { min-width: 34px; min-height: 8px; border-radius: 99px; } window .motyw-okno.jasne .kolor-mono { background: #1d1d1f; } window .motyw-okno.ciemne .kolor-mono { background: #f5f5f7; } .motyw-pasek { padding: 5px 8px; min-height: 12px; } .motyw-ikona { min-width: 12px; min-height: 12px; border-radius: 3px; }
.pasek-ciemny { background: rgba(28,28,30,.86); } .pasek-jasny { background: rgba(243,243,245,.90); } .pasek-kolor { filter: brightness(.55); }
row .subtitle, .caption, .mist .caption, .description { font-size: 13px; } .flaga { font-size: 25px; } .zegar-duzy { font-size: 44px; font-weight: 300; font-feature-settings: 'tnum'; } row:hover .flaga { animation: flaga 700ms ease-in-out; }
.powitanie { font-size: 34px; font-weight: 700; letter-spacing: -.5px; }
.wskok { animation: wskok 320ms ease-out both; } .skanuje { animation: puls 1.4s ease-in-out infinite; }
.dobrze { color: #2c9a56; font-weight: 600; } .zle { color: #d3414b; font-weight: 600; }
.mist .karta-stanu { background: var(--card-bg-color); border: 1px solid alpha(currentColor, .09); border-radius: 18px; padding: 22px 24px; } .mist .karta-tytul { font-size: 21px; font-weight: 700; letter-spacing: -.2px; }
.mist .kolo { border-radius: 99px; min-width: 64px; min-height: 64px; color: #fff; } .mist progressbar > trough, .mist progressbar > trough > progress { min-height: 8px; border-radius: 99px; } .mist progressbar > trough > progress { background: var(--accent-bg-color); }
.mist .konto-boczne { padding: 4px 14px 10px; } .mist .konto-boczne .heading { font-size: 14.5px; } .mist .wynik-szukania .subtitle { font-size: 13px; }
.podglad { border-radius: 16px; border: 1px solid alpha(currentColor, .10); }
''' + ''.join(f'.kolor-{n} {{ background: {k}; }}\n' for n, (_x, k, _y) in U.AKCENTY.items())

SCENA = '''
.scena, .scena label { color: #fff; }
.scena .szklo { background: rgba(20,20,22,.55); border-radius: 28px; border: 1px solid rgba(255,255,255,.14); padding: 22px; animation: wjazd 560ms cubic-bezier(.2,1.25,.4,1) both; }
.scena .szklo .boxed-list, .scena .boxed-list { background: rgba(255,255,255,.08); border-radius: 20px; }
.scena .hej { font-size: 82px; font-weight: 800; letter-spacing: -2px; text-shadow: 0 6px 30px rgba(0,0,0,.45); }
.scena .naglowek { font-size: 32px; font-weight: 800; letter-spacing: -.5px; }
.scena .podpis { font-size: 16px; font-weight: 500; color: rgba(255,255,255,.82); }
.scena button.dalej { font-size: 17px; font-weight: 800; padding: 13px 38px; border-radius: 99px; background: #f5f5f7; color: #1d1d1f; box-shadow: none; }
.scena button.dalej label { color: #1d1d1f; } .scena button.dalej:hover { background: #ffffff; }
.scena button.wstecz { font-weight: 700; border-radius: 99px; background: rgba(255,255,255,.12); color: #fff; }
.scena button.uklad:not(:checked) label.heading { color: #fff; }
.scena button.karta-wyboru { padding: 0; border-radius: 24px; background: rgba(24,24,27,.62); border: 1px solid rgba(255,255,255,.14); color: #fff; box-shadow: none; transition: background 160ms, border-color 160ms; } .scena button.karta-wyboru:hover, .scena button.karta-wyboru:focus-visible { background: rgba(70,70,76,.72); border-color: rgba(255,255,255,.34); } .scena button.karta-wyboru .heading { font-size: 18px; } .scena button.karta-wyboru .podpis-maly { font-size: 14px; font-weight: 400; color: rgba(255,255,255,.72); }
.scena .kropka { min-width: 9px; min-height: 9px; border-radius: 99px; background: rgba(255,255,255,.35); transition: all 380ms cubic-bezier(.2,1.6,.4,1); }
.scena .kropka.tu { min-width: 30px; background: #f5f5f7; }
.scena headerbar { background: transparent; box-shadow: none; }
'''
def css(): return U.styl_gtk(4) + BAZA + SCENA

# Tryb lekki albo slaby procesor bez karty 3D: zadnych animacji w oknach, bo mialyby kilka klatek i wygladaly jak nakladajace sie obrazy.
BEZ3D = os.environ.get('GSK_RENDERER') == 'cairo'
SPOKOJ = os.environ.get('MISTOS_LEKKO') == '1' or BEZ3D and (os.cpu_count() or 1) < 4
# Bez karty 3D zostaja krotkie ruchy, ale nic, co trwa bez konca: ciagle przerysowywanie zajmowaloby procesor
STALE = '.ai .mysli, .ai .budzi, .sklep .szkielet, .skanuje { animation: none; }\n' if BEZ3D else ''

def ustawienia_gtk(gtk):
    """Czcionka, ikony, kursor i animacje prosto z ustawien systemu (start.py wylacza czytanie ich przez portal); zmiany widac od razu."""
    g = U.ustawienie(U.IFACE)
    if not g: return None
    WPROST = {'font-name': 'gtk-font-name', 'icon-theme': 'gtk-icon-theme-name', 'cursor-theme': 'gtk-cursor-theme-name', 'cursor-size': 'gtk-cursor-theme-size', 'enable-animations': 'gtk-enable-animations', 'cursor-blink': 'gtk-cursor-blink', 'cursor-blink-time': 'gtk-cursor-blink-time', 'overlay-scrolling': 'gtk-overlay-scrolling', 'gtk-enable-primary-paste': 'gtk-enable-primary-paste'}
    def ustaw(_g, k):
        try:
            if k in WPROST: gtk.set_property(WPROST[k], g.get_value(k).unpack())
            elif k == 'text-scaling-factor': gtk.set_property('gtk-xft-dpi', round(96 * 1024 * g.get_double(k)))
            elif k == 'font-antialiasing': w = g.get_string(k); gtk.set_property('gtk-xft-antialias', int(w != 'none')); gtk.set_property('gtk-xft-rgba', g.get_string('font-rgba-order') if w == 'rgba' else 'none')
            elif k == 'font-hinting': w = g.get_string(k); gtk.set_property('gtk-xft-hinting', int(w != 'none')); gtk.set_property('gtk-xft-hintstyle', 'hint' + w)
        except (TypeError, ValueError): pass   # inna wersja GTK bez tego ustawienia
    mam = g.get_property('settings-schema').list_keys(); [ustaw(g, k) for k in (*WPROST, 'text-scaling-factor', 'font-antialiasing', 'font-hinting') if k in mam]; g.connect('changed', ustaw); return g
def zaloz(app, dodatki='', motyw='system'):
    """Naklada wspolny wyglad na wszystkie okna programu i pilnuje zmian: kolor, jasny/ciemny i przyciski okien zmieniaja sie od razu.
    motyw: 'system' (jak w Ustawieniach), 'ciemny' albo 'jasny'; pozniejsza zmiana: app.mist_motyw = ... i app.mist_odswiez()."""
    import gi
    gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
    from gi.repository import Adw, Gdk, Gtk
    __import__('os').environ.pop('ADW_DISABLE_PORTAL', None)   # patrz start.py
    if getattr(app, 'mist_styl', None): return
    app.mist_styl = s = Gtk.CssProvider(); st, gtk = Adw.StyleManager.get_default(), Gtk.Settings.get_default(); app.mist_dodatki = dodatki; app.mist_motyw = motyw; stan = [None]
    app.mist_gtk = ustawienia_gtk(gtk)
    app.mist_sledzi = [g for g in (U.ustawienie(U.IFACE), U.ustawienie(U.WM), U.ustawienie(U.PULPIT)) if g]
    def odswiez(*_x):
        ciemno = app.mist_motyw == 'ciemny' or app.mist_motyw == 'system' and U.ciemny(); teraz = (ciemno, U.obecny_akcent(), U.czytaj(U.PULPIT, 'przyciski-styl'))
        gtk.set_property('gtk-decoration-layout', U.czytaj(U.WM, 'button-layout', ':close'))
        if teraz == stan[0]: return
        stan[0] = teraz; st.set_color_scheme(Adw.ColorScheme.FORCE_DARK if ciemno else Adw.ColorScheme.FORCE_LIGHT)
        if s.find_property('prefers-color-scheme'): s.set_property('prefers-color-scheme', Gtk.InterfaceColorScheme.DARK if ciemno else Gtk.InterfaceColorScheme.LIGHT)
        s.load_from_string(css() + (app.mist_dodatki() if callable(app.mist_dodatki) else app.mist_dodatki) + STALE)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), s, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)   # nad gtk.css uzytkownika, ktory czyta sie tylko przy starcie
    for g in app.mist_sledzi: g.connect('changed', odswiez)
    if SPOKOJ: gtk.set_property('gtk-enable-animations', False)
    app.mist_odswiez = odswiez; odswiez()

def rozmiar_okna(w, szer, wys):
    """Wielkosc okna na start: nigdy wieksza niz ok. 4/5 ekranu, zeby okno mialo wokol siebie miejsce i dalo sie je zlapac za krawedz."""
    from gi.repository import Gdk
    m = [x.get_geometry() for x in Gdk.Display.get_default().get_monitors()]
    if m: szer = min(szer, int(min(g.width for g in m) * .8)); wys = min(wys, int((min(g.height for g in m) - 88) * .88))
    w.set_default_size(szer, wys)
