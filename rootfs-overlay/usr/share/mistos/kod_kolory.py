"""Kolory kodu w MistCode: gotowe zestawy, wlasne zmiany i zamiana na styl GtkSourceView. Te same wiersze ustawien sa w edytorze i w Ustawieniach."""
import os
from gi.repository import Adw, Gdk, GLib, Gtk
import ustawienia as U
from tlumaczenia import _

SCH = 'pl.mistos.kod'
ROLE = [('slowo', 'Słowa kluczowe', 'def, if, return'), ('funkcja', 'Nazwy funkcji', 'print, moja_funkcja'), ('napis', 'Teksty w cudzysłowie', '"cześć"'), ('liczba', 'Liczby', '42, 3.14'), ('komentarz', 'Komentarze', '# notatka'), ('typ', 'Klasy i typy', 'class, int'), ('stala', 'Wartości stałe', 'True, None'), ('nawias', 'Nawiasy', '( ) [ ] { }'), ('tekst', 'Zwykły tekst', ''), ('tlo', 'Tło', ''), ('linia', 'Wiersz z kursorem', ''), ('zaznaczenie', 'Zaznaczenie', '')]
ZESTAWY = {  # w kolejnosci ROLE
    'klasyczny': ('Klasyczny ciemny', '#569cd6 #e6d877 #ce9178 #b5cea8 #6a9955 #4ec9b0 #569cd6 #ffd700 #d4d4d4 #1e1e1e #2a2a2b #264f78'),
    'nocny': ('Nocny', '#ff7b72 #d2a8ff #a5d6ff #79c0ff #8b949e #ffa657 #79c0ff #f2cc60 #e6edf3 #0d1117 #171d26 #2b4a72'),
    'grafit': ('Grafitowy MistOS', '#f5f5f7 #c9ccd3 #9fc7a4 #d8c08f #7d7f87 #aebfd6 #d8c08f #8f929a #dcdde1 #1b1b1d #252528 #44464d'),
    'neon': ('Neonowy', '#ff4fa3 #35e6d0 #c8ff5a #ffb454 #6b6f8d #7aa2ff #ff8a5c #ffe45e #ecebff #0b0a14 #171528 #3b2f6b'),
    'jasny': ('Jasny', '#0f4fd6 #795e26 #a31515 #098658 #5f8a4e #267f99 #0f4fd6 #a86b00 #1f1f1f #ffffff #f3f4f6 #b9d7fb'),
    'papier': ('Biały MistOS', '#111113 #3d5a80 #2f7d4f #9a5b13 #8c8f97 #5b4b8a #9a5b13 #6d7078 #2a2a2d #fafafa #efeff1 #d3d8e2'),
}
def gs(): return U.ustawienie(SCH)
def czytaj(k, d=None): g = gs(); return g.get_value(k).unpack() if g else d
def kolory(zestaw=None):
    z = zestaw or czytaj('motyw', 'klasyczny'); w = dict(zip([r[0] for r in ROLE], ZESTAWY.get(z, ZESTAWY['klasyczny'])[1].split()))
    return w if zestaw else {**w, **{k: v for k, v in (czytaj('kolory') or {}).items() if k in w and Gdk.RGBA().parse(v)}}
def ciemne(k): c = Gdk.RGBA(); c.parse(k['tlo']); return .299 * c.red + .587 * c.green + .114 * c.blue < .5
def mieszaj(a, b, t):
    x, y = Gdk.RGBA(), Gdk.RGBA(); x.parse(a); y.parse(b); return '#%02x%02x%02x' % tuple(round(255 * (p * (1 - t) + q * t)) for p, q in ((x.red, y.red), (x.green, y.green), (x.blue, y.blue)))
def schemat():
    """Zapisuje obecne kolory jako styl GtkSourceView; zwraca (katalog, identyfikator)."""
    k = kolory(); kat = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'kod'); os.makedirs(kat, exist_ok=True); import hashlib; ident = 'mistos-' + hashlib.sha1(repr(sorted(k.items())).encode()).hexdigest()[:10]; p = os.path.join(kat, ident + '.xml')
    if not os.path.exists(p):
        for f in os.listdir(kat): f.startswith('mistos-') and os.remove(os.path.join(kat, f))
        cich = mieszaj(k['tekst'], k['tlo'], .55); S = lambda n, **a: f'<style name="{n}" ' + ' '.join(f'{x}="{y}"' for x, y in a.items()) + '/>\n'
        t = f'<?xml version="1.0" encoding="UTF-8"?>\n<style-scheme id="{ident}" name="MistCode" version="1.0"><metadata><property name="variant">{"dark" if ciemne(k) else "light"}</property></metadata>\n' + S('text', foreground=k['tekst'], background=k['tlo']) + S('selection', background=k['zaznaczenie']) + S('cursor', foreground=k['tekst']) + S('current-line', background=k['linia']) + S('line-numbers', foreground=cich, background=k['tlo']) + S('current-line-number', foreground=k['tekst'], background=k['linia'])
        t += S('bracket-match', foreground=k['nawias'], background=mieszaj(k['tlo'], k['nawias'], .28), bold='true') + S('search-match', background=mieszaj(k['tlo'], '#e0a11a', .45)) + S('map-overlay', background=mieszaj(k['tlo'], k['tekst'], .5)) + S('right-margin', foreground=cich)
        for rola, st in {'slowo': 'keyword statement type-qualifier preprocessor reserved', 'funkcja': 'function builtin', 'napis': 'string character special-char', 'liczba': 'number decimal floating-point base-n-integer', 'komentarz': 'comment shebang doc-comment-element', 'typ': 'type identifier', 'stala': 'constant boolean special-constant', 'tekst': 'operator'}.items():
            for s in st.split(): t += S('def:' + s, foreground=k[rola], **({'italic': 'true'} if rola == 'komentarz' else {}))
        t += S('def:error', underline='error') + S('def:heading', foreground=k['slowo'], bold='true') + S('def:link-destination', foreground=k['typ']) + S('def:emphasis', italic='true') + S('def:strong-emphasis', bold='true') + S('xml:element-name', foreground=k['slowo']) + S('xml:tags', foreground=k['slowo']) + S('xml:attribute-name', foreground=k['typ']) + S('xml:attribute-value', foreground=k['napis']) + S('html:tag', foreground=k['slowo']) + S('html:attrib-name', foreground=k['typ']) + S('css:property-name', foreground=k['typ']) + S('css:known-property-values', foreground=k['napis']) + S('json:keyname', foreground=k['typ']) + S('diff:added-line', foreground=k['liczba']) + S('diff:removed-line', foreground=k['slowo']) + '</style-scheme>\n'
        with open(p, 'w', encoding='utf-8') as f: f.write(t)
    return kat, ident

PROBKA = [[('slowo', 'def '), ('funkcja', 'powitaj'), ('nawias', '('), ('tekst', 'imie'), ('nawias', ')'), ('tekst', ':')], [('komentarz', '    # wita po imieniu')], [('slowo', '    if '), ('tekst', 'imie == '), ('stala', 'None'), ('tekst', ':')], [('slowo', '        return '), ('liczba', '0')], [('funkcja', '    print'), ('nawias', '('), ('napis', '"Cześć " '), ('tekst', '+ imie'), ('nawias', ')')]]
def podglad(k, px=13):
    """Kawalek kodu w danych kolorach."""
    l = Gtk.Label(xalign=0, margin_top=12, margin_bottom=12, margin_start=14, margin_end=14); l.set_markup(f'<span font_family="monospace" size="{px * 768}">' + '\n'.join(''.join(f'<span foreground="{k[r]}">{GLib.markup_escape_text(t)}</span>' for r, t in w) for w in PROBKA) + '</span>'); b = Gtk.Box(); b.append(l); s = Gtk.CssProvider(); s.load_from_string(f'.probka {{ background: {k["tlo"]}; border-radius: 12px; }}'); b.add_css_class('probka'); b.get_style_context().add_provider(s, Gtk.STYLE_PROVIDER_PRIORITY_USER + 2); return b
def wybor_zestawu(po=None, kolumn=2):
    """Karty z podgladem zestawow; klikniecie ustawia zestaw i kasuje wlasne zmiany."""
    f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=1, max_children_per_line=kolumn, column_spacing=10, row_spacing=10); gr = None; ob = czytaj('motyw', 'klasyczny')
    for n, (naz, _k) in ZESTAWY.items():
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); v.append(podglad(kolory(n), 11)); v.append(Gtk.Label(label=_(naz), css_classes=['heading'])); b = Gtk.ToggleButton(child=v, active=n == ob, group=gr); gr = gr or b; b.add_css_class('uklad')
        def klik(b, n=n):
            if b.get_active(): g = gs(); g.set_value('kolory', GLib.Variant('a{ss}', {})); g.set_string('motyw', n); po and po()
        b.connect('clicked', klik); f.append(Gtk.FlowBoxChild(child=b, focusable=False))
    return f
def wiersze_kolorow():
    """Kazdy kolor osobno."""
    g = Adw.PreferencesGroup(title=_('Własne kolory'), description=_('Kliknij kolor, żeby go zmienić. Edytor zmienia się od razu.')); prz = {}
    def ustaw(r, b):
        if getattr(b, 'cicho', False): return
        c = b.get_rgba(); d = dict(czytaj('kolory') or {}); d[r] = '#%02x%02x%02x' % tuple(round(255 * x) for x in (c.red, c.green, c.blue)); gs().set_value('kolory', GLib.Variant('a{ss}', d))
    for r, n, p in ROLE: b = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False, title=_(n)), valign=Gtk.Align.CENTER); w = Adw.ActionRow(title=_(n), subtitle=GLib.markup_escape_text(p), activatable_widget=b); w.add_suffix(b); g.add(w); prz[r] = b; b.connect('notify::rgba', lambda b, _x, r=r: ustaw(r, b))
    def odswiez(*_x):
        for r, k in kolory().items(): c = Gdk.RGBA(); c.parse(k); prz[r].cicho = True; prz[r].set_rgba(c); prz[r].cicho = False
    odswiez(); g.sledzi = gs(); i = g.sledzi.connect('changed', odswiez); g.connect('destroy', lambda _x: g.sledzi.disconnect(i)); x = Gtk.Button(label=_('Przywróć kolory zestawu'), css_classes=['flat'], valign=Gtk.Align.CENTER); x.connect('clicked', lambda _x: gs().set_value('kolory', GLib.Variant('a{ss}', {}))); g.set_header_suffix(x); return g
def wiersze_edytora():
    g = gs(); w = []
    def prz(k, t, o=''): r = Adw.SwitchRow(title=t, subtitle=o); g.bind(k, r, 'active', 0); return r
    def licz(k, t, a, b): r = Adw.SpinRow.new_with_range(a, b, 1); r.set_title(t); g.bind(k, r, 'value', 0); return r
    a = Adw.PreferencesGroup(title=_('Pisanie')); [a.add(x) for x in (prz('podpowiedzi', _('Podpowiedzi podczas pisania'), _('Lista słów, funkcji i szablonów pod kursorem')), prz('bledy', _('Podkreślaj błędy'), 'Python, JSON'), prz('domykaj', _('Domykaj nawiasy i cudzysłowy')), prz('autozapis', _('Zapisuj automatycznie'), _('Sekundę po ostatniej zmianie')))]
    b = Adw.PreferencesGroup(title=_('Wygląd edytora')); [b.add(x) for x in (licz('czcionka', _('Wielkość czcionki'), 8, 40), licz('wciecie', _('Szerokość wcięcia'), 1, 8), prz('spacje', _('Klawisz Tab wstawia spacje')), prz('numery', _('Numery wierszy')), prz('minimapa', _('Podgląd całego pliku z prawej')), prz('zawijaj', _('Zawijaj długie wiersze')))]; return [a, b]
