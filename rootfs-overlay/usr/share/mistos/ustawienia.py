"""Wspolna logika personalizacji MistOS (bez okien, latwa do testowania)."""
import json, os, subprocess
from gi.repository import Gio, GLib

TAPETY = '/usr/share/backgrounds/mistos'
AKCENTY = {  # nazwa akcentu GNOME: (opis, kolor, motyw Yaru)
    'teal': ('Morski', '#2fa8a5', 'Yaru-prussiangreen'), 'blue': ('Niebieski', '#3584e4', 'Yaru-blue'),
    'purple': ('Fioletowy', '#9141ac', 'Yaru-purple'), 'pink': ('Różowy', '#d56199', 'Yaru-magenta'),
    'red': ('Czerwony', '#e62d42', 'Yaru-red'), 'orange': ('Pomarańczowy', '#ed5b00', 'Yaru'),
    'yellow': ('Żółty', '#c88800', 'Yaru-yellow'), 'green': ('Zielony', '#3a944a', 'Yaru-olive'),
    'slate': ('Grafitowy', '#6f8396', 'Yaru-sage'),
}
IFACE, DOK, WM = 'org.gnome.desktop.interface', 'org.gnome.shell.extensions.dash-to-dock', 'org.gnome.desktop.wm.preferences'
TLO, IKONY, PULPIT = 'org.gnome.desktop.background', 'org.gnome.shell.extensions.ding', 'pl.mistos.pulpit'
PRZYCISKI = {'lewo': 'close,minimize,maximize:appmenu', 'prawo': 'appmenu:minimize,maximize,close'}

UKLADY = {
    'windows': ('Jak Windows', 'Pasek przez cały ekran, podgląd okien po najechaniu', {
        DOK: {'dock-position': 'BOTTOM', 'extend-height': True, 'dock-fixed': True, 'always-center-icons': True, 'autohide': True,
              'show-apps-at-top': True, 'transparency-mode': 'FIXED', 'background-opacity': 0.8, 'dash-max-icon-size': 44,
              'running-indicator-style': 'DEFAULT', 'click-action': 'minimize-or-previews'},
        PULPIT: {'pasek-styl': 'auto', 'szukaj': 'pole'}, WM: {'button-layout': PRZYCISKI['prawo']}}),
    'mac': ('Jak Mac', 'Dok pośrodku, ikony unoszą się pod kursorem', {
        DOK: {'dock-position': 'BOTTOM', 'extend-height': False, 'dock-fixed': True, 'always-center-icons': False, 'autohide': True,
              'show-apps-at-top': True, 'transparency-mode': 'FIXED', 'background-opacity': 0.55, 'dash-max-icon-size': 52,
              'running-indicator-style': 'DEFAULT', 'click-action': 'focus-or-appspread'},
        PULPIT: {'pasek-styl': 'auto', 'szukaj': 'ikona'}, WM: {'button-layout': PRZYCISKI['prawo']}}),
    'konsola': ('Jak konsola', 'Duże ikony, dok chowa się sam i nie zasłania gier', {
        DOK: {'dock-position': 'BOTTOM', 'extend-height': False, 'dock-fixed': False, 'always-center-icons': False, 'autohide': True,
              'show-apps-at-top': True, 'transparency-mode': 'FIXED', 'background-opacity': 0.55, 'dash-max-icon-size': 72,
              'running-indicator-style': 'DEFAULT', 'click-action': 'focus-or-appspread'},
        PULPIT: {'pasek-styl': 'auto', 'szukaj': 'ikona'}, WM: {'button-layout': PRZYCISKI['prawo']}}),
}

MOTYWY = {  # nazwa: (opis, tapeta jasna, tapeta ciemna, akcent, ciemny, kolor paska)
    'klasyczny': ('Klasyczny jasny', '0-klasyczna-jasna', '0-klasyczna-ciemna', 'mono', False, 'auto'), 'klasyczny-ciemny': ('Klasyczny ciemny', '0-klasyczna-jasna', '0-klasyczna-ciemna', 'mono', True, 'auto'), 'szary': ('Szary', '0-klasyczna-szara', None, 'mono', True, '#3a3a3d'),
    'niebieski': ('Klasyczny niebieski', '0-klasyczna-jasna', '0-klasyczna-ciemna', 'blue', False, 'auto'), 'grafit': ('Grafit', '6-grafit', None, 'slate', True, 'auto'), 'mgla': ('Mgła', '1-mgla', None, 'teal', True, 'auto'), 'ocean': ('Ocean', 'a-ocean', None, 'blue', True, 'przezroczysty'),
    'noc': ('Noc', '3-noc', None, 'purple', True, 'auto'), 'neon': ('Neon', '7-neon', None, 'pink', True, 'kolor'), 'zachod': ('Zachód', '4-zachod', None, 'orange', True, 'kolor'), 'zorza': ('Zorza', 'c-zorza', None, 'green', True, 'przezroczysty'), 'las': ('Las', '5-las', None, 'green', True, 'auto'),
    'lod': ('Lód', '8-lod', None, 'blue', False, 'auto'), 'wisnia': ('Wiśnia', 'b-wisnia', None, 'pink', False, 'auto'), 'pustynia': ('Pustynia', '9-pustynia', None, 'yellow', False, 'auto'), 'swit': ('Świt', '2-swit', None, 'red', False, 'auto'),
}
MONO = ('#1d1d1f', '#f5f5f7')   # wyroznienie czarno-biale: na jasnym i na ciemnym

_cache = {}
def ustawienie(schemat, klucz=None):
    """Zwraca Gio.Settings albo None, gdy schematu lub klucza nie ma w systemie."""
    if schemat not in _cache:
        s = Gio.SettingsSchemaSource.get_default().lookup(schemat, True)
        _cache[schemat] = (Gio.Settings.new(schemat), s) if s else (None, None)
    g, s = _cache[schemat]
    return g if g and (klucz is None or s.has_key(klucz)) else None

def czytaj(schemat, klucz, domyslnie=None):
    g = ustawienie(schemat, klucz)
    return g.get_value(klucz).unpack() if g else domyslnie

def zapisz(schemat, klucz, wartosc):
    g = ustawienie(schemat, klucz)
    if not g: return False
    return g.set_value(klucz, GLib.Variant(g.get_value(klucz).get_type_string(), wartosc))

def przejscie():
    """Pulpit zatrzymuje na chwile stary obraz ekranu i plynnie go rozwiewa; wolac tuz przed zmiana wygladu."""
    try: Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync('org.gnome.Shell', '/pl/mistos/Wyglad', 'pl.mistos.Wyglad', 'Przejscie', None, None, Gio.DBusCallFlags.NO_AUTO_START, 700, None)
    except GLib.Error: pass   # ekran powitalny plyty albo inny pulpit
def zastosuj_uklad(nazwa):
    przejscie()
    for schemat, klucze in UKLADY[nazwa][2].items():
        for k, w in klucze.items(): zapisz(schemat, k, w)

def obecny_uklad():
    for nazwa, (_, _, grupy) in UKLADY.items():
        d = grupy[DOK]
        if all(czytaj(DOK, k) == d[k] for k in ('dock-position', 'extend-height', 'dock-fixed')) :
            return nazwa
    return None

def ciemny(): return czytaj(IFACE, 'color-scheme') == 'prefer-dark'

def obecny_akcent():
    """'mono', nazwa akcentu systemowego albo wlasny '#rrggbb'."""
    a = czytaj(PULPIT, 'akcent', 'systemowy'); return czytaj(IFACE, 'accent-color', 'slate') if a == 'systemowy' else a
def najblizszy(hex_):
    rgb = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    return min(AKCENTY, key=lambda n: sum((x - y) ** 2 for x, y in zip(rgb(AKCENTY[n][1]), rgb(hex_))))
def kolor_akcentu(ciemne=None):
    a = obecny_akcent(); return MONO[ciemny() if ciemne is None else ciemne] if a == 'mono' else a if a.startswith('#') else AKCENTY.get(a, AKCENTY['slate'])[1]
def ustaw_wyglad(akcent=None, czy_ciemny=None):
    """akcent: 'mono', nazwa z AKCENTY albo '#rrggbb'."""
    przejscie(); akcent = akcent or obecny_akcent(); czy_ciemny = ciemny() if czy_ciemny is None else czy_ciemny
    systemowy = 'slate' if akcent == 'mono' else najblizszy(akcent) if akcent.startswith('#') else akcent if akcent in AKCENTY else 'slate'
    zapisz(IFACE, 'color-scheme', 'prefer-dark' if czy_ciemny else 'prefer-light')
    zapisz(IFACE, 'accent-color', systemowy); zapisz(PULPIT, 'akcent', akcent if akcent == 'mono' or akcent.startswith('#') else 'systemowy')
    zapisz(IFACE, 'gtk-theme', AKCENTY[systemowy][2] + ('-dark' if czy_ciemny else ''))
    zapisz(IFACE, 'icon-theme', 'MistOS-' + systemowy)
    if czytaj(PULPIT, 'pasek-kolor') in ('kolor', 'auto'): kolor_paska()
    styl_programow()

def _przyciemnij(hex_, ile): return '#' + ''.join(f'{int(int(hex_[i:i + 2], 16) * ile):02x}' for i in (1, 3, 5))
def kolor_paska(nazwa=None):
    """Kolor paska zadan; "auto" idzie za jasnym lub ciemnym motywem, "kolor" za akcentem, wiec wolane takze po ich zmianie."""
    nazwa = nazwa or czytaj(PULPIT, 'pasek-kolor', 'auto'); zapisz(PULPIT, 'pasek-kolor', nazwa); a = kolor_akcentu()
    k = {'auto': '#1c1c1e' if ciemny() else '#f3f3f5', 'ciemny': '#1c1c1e', 'jasny': '#f3f3f5', 'kolor': a if obecny_akcent() == 'mono' else _przyciemnij(a, .52)}.get(nazwa)
    if k: zapisz(DOK, 'custom-background-color', True); zapisz(DOK, 'background-color', k)
    if nazwa == 'przezroczysty': zapisz(DOK, 'background-opacity', 0.0)
    elif czytaj(DOK, 'background-opacity', .86) < .05: zapisz(DOK, 'background-opacity', .86)

def _plik_tapety(n): return os.path.join(TAPETY, n + '.jpg')
def zastosuj_motyw(nazwa):
    _o, jasna, ciemna, akcent, ciemny_, pasek = MOTYWY[nazwa]
    ustaw_tapete(_plik_tapety(jasna), _plik_tapety(ciemna or jasna)); ustaw_wyglad(akcent, ciemny_); kolor_paska(pasek)
def obecny_motyw():
    tlo = str(czytaj(TLO, 'picture-uri', ''))
    return next((n for n, (_o, j, _c, a, c, _p) in MOTYWY.items() if tlo.endswith(f'/{j}.jpg') and obecny_akcent() == a and ciemny() == c), None)

def ustaw_tapete(sciezka, ciemna=None):
    przejscie()
    for k, s in (('picture-uri', sciezka), ('picture-uri-dark', ciemna or sciezka)): zapisz(TLO, k, Gio.File.new_for_path(s).get_uri())
    if czytaj(TLO, 'picture-options') == 'none': zapisz(TLO, 'picture-options', 'zoom')

# --- motywy zapisane przez uzytkownika: zdjecie wszystkich kluczy wygladu
def _klucze_motywu(): return {IFACE: ['color-scheme', 'accent-color', 'gtk-theme', 'icon-theme', 'font-name', 'document-font-name', 'cursor-theme', 'cursor-size'], TLO: ['picture-uri', 'picture-uri-dark', 'picture-options', 'primary-color', 'secondary-color', 'color-shading-type'],
    PULPIT: ['akcent', 'przezroczystosc', 'przyciski-styl', 'start-uklad', 'start-rozmiar', 'szukaj', 'okna', 'rog', 'gorny-pasek', 'pasek-kolor', 'animowane-tlo', 'animowane-ile'], WM: ['button-layout'],
    DOK: list(UKLADY['mac'][2][DOK]) + ['custom-background-color', 'background-color']}
def wlasne_motywy():
    try: return json.loads(czytaj(PULPIT, 'wlasne-motywy', '{}'))
    except ValueError: return {}
def zapisz_motyw(nazwa):
    m = wlasne_motywy(); m[nazwa] = {s: {k: g.get_value(k).print_(True) for k in ks if (g := ustawienie(s, k))} for s, ks in _klucze_motywu().items()}; zapisz(PULPIT, 'wlasne-motywy', json.dumps(m))
def usun_motyw(nazwa): m = wlasne_motywy(); m.pop(nazwa, None); zapisz(PULPIT, 'wlasne-motywy', json.dumps(m))
def zastosuj_wlasny(nazwa):
    przejscie()
    for s, ks in wlasne_motywy().get(nazwa, {}).items():
        for k, w in ks.items():
            g = ustawienie(s, k)
            if g and k in _klucze_motywu().get(s, ()): g.set_value(k, GLib.Variant.parse(None, w, None, None))
    styl_programow()

# --- wyglad okien programow (GTK 3 i 4): przyciski okien, wyroznienie i szarosci
_PRZYCISKI = {
    'plaskie': 'min-width: 34px; min-height: 28px; padding: 0; margin: 0 1px; border-radius: 8px;',
    'kola': 'min-width: 26px; min-height: 26px; padding: 0; margin: 0 3px; border-radius: 99px;',
    'duze': 'min-width: 44px; min-height: 34px; padding: 0; margin: 0; border-radius: 6px;',
}
def styl_gtk(wersja):
    """CSS dla programow. Wersja 4 obejmuje takze libadwaita, wersja 3 starsze okna."""
    s = czytaj(PULPIT, 'przyciski-styl', 'plaskie'); wym = _PRZYCISKI.get(s, _PRZYCISKI['plaskie']); tlo = 'alpha(currentColor, .10)' if s == 'kola' else 'transparent'
    b = 'windowcontrols > button' if wersja == 4 else 'headerbar button.titlebutton'; css = '/* MistOS: wyglad programow. Plik tworzony z Ustawien, zmiany reczne wpisuj do gtk.css */\n'
    css += f'{b} {{ {wym} background: {tlo}; background-image: none; border: none; box-shadow: none; outline: none; }}\n'
    if wersja == 4: css += f'{b} > image {{ background: none; box-shadow: none; padding: 0; margin: 0; min-width: 16px; min-height: 16px; -gtk-icon-size: 16px; border-radius: 0; }}\n'
    css += f'{b}:hover {{ background: alpha(currentColor, .12); }}\n{b}:active {{ background: alpha(currentColor, .20); }}\n{b}.close:hover {{ background: #e0434d; color: #fff; }}\n{b}.close:active {{ background: #b92f39; color: #fff; }}\n{b}:backdrop {{ opacity: .6; }}\n'
    # ruch pod kursorem: tlo sie rozjasnia, krzyzyk obraca, kreska opada, kwadrat lekko rosnie
    css += f'{b} {{ transition: background-color 150ms ease-out, color 150ms ease-out; }}\n'
    if wersja == 4: css += f'{b} > image {{ transition: transform 200ms cubic-bezier(.2,.8,.2,1); }}\n{b}.close:hover > image {{ transform: rotate(90deg); }}\n{b}.minimize:hover > image {{ transform: translateY(2px); }}\n{b}.maximize:hover > image {{ transform: scale(1.14); }}\n{b}:active > image {{ transform: scale(.86); }}\n'
    if s != 'kola':   # jak w Windows: tlo przycisku siega gornej krawedzi i samego rogu okna
        szer = 54 if s == 'duze' else 46
        if wersja == 4:
            css += f'windowcontrols > button {{ min-width: {szer}px; min-height: 46px; margin: 0; padding: 0; border-radius: 0 0 12px 12px; }}\nwindowcontrols {{ border-spacing: 0; }}\n'
            css += 'windowcontrols.end:not(.empty) { margin: -6px -7px -6px 6px; }\nwindowcontrols.start:not(.empty) { margin: -6px 6px -6px -7px; }\n'
            for r, w in (('top-right', 'end > button:last-child'), ('top-left', 'start > button:first-child')): css += f'window.csd:not(.maximized):not(.fullscreen):not(.tiled):not(.tiled-top):not(.tiled-{r[4:]}) windowcontrols.{w}, dialog windowcontrols.{w} {{ border-{r}-radius: 14px; }}\n'
        else: css += f'headerbar {{ padding-right: 0; }}\nheaderbar button.titlebutton {{ min-width: {szer}px; min-height: 46px; margin: 0; padding: 0; border-radius: 0 0 12px 12px; }}\n.titlebar:not(.maximized) button.titlebutton.close:last-child {{ border-top-right-radius: 12px; }}\n'
    a = obecny_akcent()
    def kolory(ciemne):
        t = kolor_akcentu(ciemne); jasny = sum(int(t[i:i + 2], 16) * w for i, w in ((1, .299), (3, .587), (5, .114))) > 160; na = '#1d1d1f' if jasny else '#ffffff'
        kl = {'accent_bg_color': t, 'accent_fg_color': na, 'accent_color': t}
        sz = {'window_bg_color': '#1e1e20', 'view_bg_color': '#19191b', 'headerbar_bg_color': '#1e1e20', 'sidebar_bg_color': '#262628', 'secondary_sidebar_bg_color': '#222224', 'popover_bg_color': '#2c2c2e', 'dialog_bg_color': '#262628', 'card_bg_color': 'rgba(255,255,255,.065)'} if ciemne else {'window_bg_color': '#f5f5f7', 'view_bg_color': '#ffffff', 'headerbar_bg_color': '#f5f5f7', 'sidebar_bg_color': '#ececef', 'secondary_sidebar_bg_color': '#f0f0f2', 'popover_bg_color': '#ffffff', 'dialog_bg_color': '#f7f7f9', 'card_bg_color': '#ffffff'}
        return {**sz, **kl}
    if wersja == 4:
        zm = lambda c: ':root { ' + ' '.join(f'--{k.replace("_", "-")}: {v};' for k, v in kolory(c).items()) + ' }'
        galka = lambda c: ' switch:checked > slider { background: #1d1d1f; }' if kolory(c).get('accent_fg_color') == '#1d1d1f' else ' switch:checked > slider { background: #ffffff; }'
        css += zm(False) + galka(False) + '\n@media (prefers-color-scheme: dark) { ' + zm(True) + galka(True) + ' }\n'
    elif a == 'mono' or a.startswith('#'): css += ''.join(f'@define-color {n} {kolory(ciemny())["accent_bg_color"]};\n' for n in ('theme_selected_bg_color', 'accent_bg_color')) + f'@define-color theme_selected_fg_color {kolory(ciemny())["accent_fg_color"]};\n'
    return css
def styl_programow():
    """Zapisuje mistos.css i dopina go do gtk.css uzytkownika jedna linijka, nie ruszajac reszty pliku."""
    for w in (3, 4):
        kat = os.path.join(GLib.get_user_config_dir(), f'gtk-{w}.0'); os.makedirs(kat, exist_ok=True); g = os.path.join(kat, 'gtk.css'); linia = "@import url('mistos.css');"
        with open(os.path.join(kat, 'mistos.css'), 'w', encoding='utf-8') as f: f.write(styl_gtk(w))
        try: t = open(g, encoding='utf-8').read()
        except OSError: t = ''
        if linia not in t:
            with open(g, 'w', encoding='utf-8') as f: f.write(linia + '\n' + t)
def programy_flatpak():
    """Programy z MistStore dostaja te same przyciski okien: moga tylko czytac ten jeden folder ustawien wygladu."""
    try: subprocess.run(['flatpak', 'override', '--user', '--filesystem=xdg-config/gtk-4.0:ro', '--filesystem=xdg-config/gtk-3.0:ro'], capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired): pass

def tapety():
    try: return sorted(os.path.join(TAPETY, f) for f in os.listdir(TAPETY) if f.endswith('.jpg'))
    except OSError: return []

def usun_kolorowe_przyciski():
    """Wersja 0.2 dopisywala do gtk.css trzy kolorowe kropki zamiast przyciskow okna; usuwamy tylko ten blok."""
    p0, p1 = '/* mistos-przyciski: poczatek */', '/* mistos-przyciski: koniec */'
    for w in ('gtk-4.0', 'gtk-3.0'):
        p = os.path.join(GLib.get_user_config_dir(), w, 'gtk.css')
        try: t = open(p, encoding='utf-8').read()
        except OSError: continue
        a, b = t.find(p0), t.find(p1)
        if a < 0 or b < a: continue
        t = (t[:a] + t[b + len(p1):]).strip('\n')
        if t.strip():
            with open(p, 'w', encoding='utf-8') as f: f.write(t + '\n')
        else: os.remove(p)

def przywroc_domyslne():
    przejscie()
    klucze = {IFACE: ['color-scheme', 'accent-color', 'gtk-theme', 'icon-theme', 'text-scaling-factor', 'show-battery-percentage', 'clock-show-seconds', 'clock-show-weekday', 'font-name', 'document-font-name', 'cursor-theme', 'cursor-size', 'enable-animations', 'enable-hot-corners'],
              PULPIT: ['szukaj', 'start-rozmiar', 'okna', 'szybkosc', 'rog', 'gorny-pasek', 'pasek-kolor', 'animowane-tlo', 'animowane-ile', 'fale-ruch', 'akcent', 'przezroczystosc', 'przyciski-styl', 'start-uklad', 'start-kolumny', 'harmonogram', 'pokaz-slajdow', 'blokada-tlo', 'blokada-zegar', 'blokada-avatar', 'szybkie-kolumny', 'szybkie-podpisy'],
              TLO: ['picture-uri', 'picture-uri-dark', 'picture-options', 'primary-color', 'secondary-color', 'color-shading-type'], WM: ['button-layout'], IKONY: ['icon-size'],
              DOK: list(UKLADY['mac'][2][DOK]) + ['show-trash', 'custom-background-color', 'background-color']}
    for s, ks in klucze.items():
        for k in ks:
            g = ustawienie(s, k)
            if g: g.reset(k)
    styl_programow()

def kosz(widoczny):
    """Kosz w Starcie i wyszukiwarce: chowamy go wlasna kopia pliku .desktop z NoDisplay (otwieranie trash:/// dziala dalej)."""
    zapisz(PULPIT, 'kosz', bool(widoczny)); kat = os.path.join(GLib.get_user_data_dir(), 'applications'); p = os.path.join(kat, 'mistos-kosz.desktop')
    if widoczny:
        if os.path.exists(p): os.remove(p)
        return
    try: t = open('/usr/share/applications/mistos-kosz.desktop', encoding='utf-8').read()
    except OSError: return
    os.makedirs(kat, exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f: f.write(t.replace('[Desktop Entry]\n', '[Desktop Entry]\nNoDisplay=true\n', 1))
