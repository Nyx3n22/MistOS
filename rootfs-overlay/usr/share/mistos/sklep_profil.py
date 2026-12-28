"""Strony profilu w MistStore: logowanie, poziom, osiagniecia i statystyki. Kazda funkcja dostaje okno sklepu."""
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango
import subprocess
import ikony_flathub
import profil
from tlumaczenia import _
from wspolne import IkonaProgramu, blad, kafelek, na_okno, Wybor

BARWY = {'morski': '#2f9e9b', 'niebieski': '#3b82e0', 'fiolet': '#8659d6', 'roz': '#d6568f', 'pomarancz': '#e67e34', 'zielony': '#37a35d', 'czerwony': '#d94a52', 'zolty': '#d3a019', 'szary': '#74777e'}
STYL = ''.join(f'.mist .aw-{n} > avatar {{ background-image: none; background-color: {k}; color: #fff; }} .mist button.aw-wybor.aw-{n} {{ background: {k}; }}\n' for n, k in BARWY.items()) + '''
.mist button.aw-wybor { min-width: 30px; min-height: 30px; padding: 0; border-radius: 99px; } .mist button.aw-wybor:checked { box-shadow: 0 0 0 3px var(--dialog-bg-color), 0 0 0 5px var(--window-fg-color); }
.sklep button.konto { padding: 8px 10px; margin: 6px 8px 10px; border-radius: 14px; background: transparent; font-weight: 400; } .sklep button.konto:hover { background: alpha(currentColor, .07); } .sklep button.konto.tu { background: alpha(currentColor, .11); }
.sklep .plakietka { padding: 14px 16px; border-radius: 16px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, .08); } .sklep .plakietka-liczba { font-size: 21px; font-weight: 700; letter-spacing: -.4px; }
.sklep .okladka-gry { border-radius: 8px; margin: 6px 0; } .sklep .poziom { background: #1d1d1f; color: #fff; border-radius: 99px; padding: 2px 11px; font-size: 13px; font-weight: 700; } .sklep .osiagniecie { padding: 13px 14px; border-radius: 16px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, .08); }
.sklep .osiagniecie.zamkniete .kafelek { background: alpha(currentColor, .13); color: alpha(currentColor, .55); } .sklep .osiagniecie.zamkniete .karta-nazwa { opacity: .75; } .sklep .punkty { font-size: 13px; font-weight: 700; color: #c08a10; }
.sklep .osiagniecie .kafelek { min-width: 46px; min-height: 46px; border-radius: 13px; } .sklep .osiagniecie progressbar > trough, .sklep .osiagniecie progressbar > trough > progress { min-height: 5px; }
'''
def etykieta(t, *klasy, **kw): l = Gtk.Label(label=t, xalign=0, **kw); [l.add_css_class(k) for k in klasy]; return l
def awatar(p, px):
    a = Adw.Avatar(size=px, text=p['nick'], show_initials=True); a.add_css_class('aw-' + p.get('kolor', 'niebieski')); z = p.get('id') and profil.zdjecie(p['id'])
    if z:
        try: a.set_custom_image(Gdk.Texture.new_from_filename(z))
        except GLib.Error: pass   # uszkodzone zdjecie: zostaje litera
    return a

class Konto(Gtk.Button):
    """Przycisk na dole bocznego paska: zdjecie, nazwa i poziom albo zaproszenie do zalogowania."""
    def __init__(self, okno): super().__init__(); self.add_css_class('konto'); self.connect('clicked', lambda _x: okno.pokaz('profil')); self.odswiez()
    def odswiez(self):
        p = profil.aktywny(); b = Gtk.Box(spacing=11)
        if p: s = profil.stan(p['id'], False); b.append(awatar(p, 36)); t, o = p['nick'], _('Poziom {}').format(s['poziom'])
        else: b.append(Adw.Avatar(size=36, icon_name='avatar-default-symbolic')); t, o = _('Zaloguj się'), _('Osiągnięcia i czas gry')
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER); v.append(etykieta(t, 'heading', ellipsize=Pango.EllipsizeMode.END)); v.append(etykieta(o, 'karta-dol', ellipsize=Pango.EllipsizeMode.END)); b.append(v); self.set_child(b)

def zapytaj_pin(okno, p, dalej):
    if not p.get('pin'): dalej(); return
    pole = Adw.PasswordEntryRow(title=_('Hasło')); g = Adw.PreferencesGroup(); g.add(pole); d = Adw.AlertDialog(heading=p['nick'], body=_('Wpisz hasło konta, aby się zalogować.'), extra_child=g); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zaloguj się')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_default_response('tak')
    pole.connect('entry-activated', lambda _x: (d.emit('response', 'tak'), d.force_close()))
    def odp(_d, r):
        if r != 'tak' or getattr(d, 'po', False): return
        d.po = True
        if profil.pasuje(p, pole.get_text()): dalej()
        else: okno.dymki.add_toast(Adw.Toast(title=_('Złe hasło')))
    d.connect('response', odp); d.present(okno); pole.grab_focus()

def nowe_haslo(i, h):
    """Zmiana hasla zmienia tez klucz kopii w chmurze."""
    profil.ustaw_pin(i, h)
    try: import konto_chmura as C; C.wlaczone(i) and C.wlacz(i, h)
    except ImportError: pass   # bez biblioteki szyfrujacej kopii w chmurze nie ma
def edytuj(okno, p=None):
    """Nowy profil albo zmiana obecnego."""
    stan = {'kolor': (p or {}).get('kolor', 'niebieski'), 'zdjecie': False}; d = Adw.Dialog(title=_('Edytuj konto') if p else _('Nowe konto'), content_width=420); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_start=20, margin_end=20, margin_bottom=20)
    miejsce = Gtk.Box(halign=Gtk.Align.CENTER); v.append(miejsce); nick = Adw.EntryRow(title=_('Nazwa')); nick.set_text(p['nick'] if p else GLib.get_real_name() if GLib.get_real_name() not in ('Unknown', '') else GLib.get_user_name()); pin = Adw.PasswordEntryRow(title=_('Hasło (nieobowiązkowe)') if not (p or {}).get('pin') else _('Nowe hasło (puste: bez zmian)'))
    def rysuj():
        while miejsce.get_first_child(): miejsce.remove(miejsce.get_first_child())
        a = awatar({'nick': nick.get_text() or '?', 'kolor': stan['kolor'], 'id': (p or {}).get('id') if stan['zdjecie'] is False else None}, 92)
        if stan['zdjecie']: a.set_custom_image(Gdk.Texture.new_from_filename(stan['zdjecie']))
        miejsce.append(a); wl = bool(stan['zdjecie']) or stan['zdjecie'] is False and bool(p and profil.zdjecie(p['id'])); k.set_visible(not wl); c.set_visible(wl)   # kolor tla ma sens tylko bez wlasnego zdjecia
    def wybierz(_x):
        f = Gtk.FileFilter(name=_('Zdjęcia')); [f.add_mime_type(m) for m in ('image/png', 'image/jpeg', 'image/webp')]
        def koniec(o, r):
            try: s = o.open_finish(r).get_path(); Gdk.Texture.new_from_filename(s); stan['zdjecie'] = s; rysuj()
            except GLib.Error: pass   # anulowano albo to nie zdjecie
        Wybor(title=_('Wybierz zdjęcie'), default_filter=f).open(okno, None, koniec)
    k = Gtk.Box(spacing=9, halign=Gtk.Align.CENTER); pierwszy = None
    for n in profil.KOLORY:
        b = Gtk.ToggleButton(active=n == stan['kolor'], group=pierwszy); pierwszy = pierwszy or b; b.add_css_class('aw-wybor'); b.add_css_class('aw-' + n); b.connect('toggled', lambda b, n=n: b.get_active() and (stan.update(kolor=n), rysuj())); k.append(b)
    z = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER); a = Gtk.Button(label=_('Wybierz zdjęcie')); a.connect('clicked', wybierz); c = Gtk.Button(label=_('Bez zdjęcia')); c.connect('clicked', lambda _x: (stan.update(zdjecie=None), rysuj())); [x.add_css_class('wez') or z.append(x) for x in (a, c)]
    v.append(k); v.append(z); g = Adw.PreferencesGroup(description=_('Konto jest na tym komputerze. Zaszyfrowaną kopię we własnej chmurze włączysz w Ustawieniach, MistAccount.')); g.add(nick); g.add(pin); v.append(g)
    ok = Gtk.Button(label=_('Zapisz') if p else _('Załóż konto'), halign=Gtk.Align.CENTER); ok.add_css_class('glowny'); ok.add_css_class('suggested-action'); v.append(ok); nick.connect('changed', lambda _x: (ok.set_sensitive(bool(nick.get_text().strip())), rysuj())); rysuj()
    def zapisz(_x):
        n, pi = nick.get_text().strip(), pin.get_text()
        if not n: return
        i = p['id'] if p else profil.zaloz(n, stan['kolor'], pi)
        if p: profil.zmien(i, nick=n[:32], kolor=stan['kolor']); pi and nowe_haslo(i, pi)
        if stan['zdjecie'] is not False:
            try: profil.ustaw_zdjecie(i, stan['zdjecie'])
            except GLib.Error as e: blad(okno, _('Nie udało się wczytać zdjęcia'), e.message)
        d.close(); okno.konto.odswiez(); okno.pokaz('profil', zapisz=False)
    ok.connect('clicked', zapisz); w = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=v, propagate_natural_height=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); w.add_top_bar(Adw.HeaderBar()); d.set_child(w); d.present(okno)

def wczytaj_plik(okno):
    f = Gtk.FileFilter(name=_('Profil MistOS')); f.add_suffix('mistprofil')
    def koniec(o, r):
        try: i = profil.importuj(o.open_finish(r).get_path())
        except GLib.Error: return
        except Exception as e: blad(okno, _('To nie jest profil MistOS'), str(e)); return   # uszkodzony albo obcy plik
        p = next(x for x in profil.lista() if x['id'] == i); zapytaj_pin(okno, p, lambda: zaloguj(okno, i))
    Wybor(title=_('Wczytaj profil'), default_filter=f).open(okno, None, koniec)
def zaloguj(okno, i): profil.zaloguj(i); okno.konto.odswiez(); okno.pokaz('profil', zapisz=False)

def strona_logowania(okno):
    v = okno.kolumna(); l = profil.lista(); okno.naglowek(v, _('Zaloguj się') if l else _('Załóż MistAccount'), _('Zbieraj osiągnięcia, zdobywaj poziomy i sprawdzaj, ile czasu grasz.'), glowny=True)
    if l:
        g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); g.add_css_class('boxed-list'); v.append(g)
        for p in l: s = profil.stan(p['id'], False); r = Adw.ActionRow(title=GLib.markup_escape_text(p['nick']), subtitle=_('Poziom {}').format(s['poziom']) + (' · ' + _('z hasłem') if p.get('pin') else ''), activatable=True); a = awatar(p, 42); a.set_margin_top(8); a.set_margin_bottom(8); r.add_prefix(a); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _x, p=p: zapytaj_pin(okno, p, lambda: zaloguj(okno, p['id']))); g.append(r)
    b = Adw.WrapBox(child_spacing=10, line_spacing=10, margin_top=6); n = Gtk.Button(label=_('Nowe konto') if l else _('Załóż konto')); n.add_css_class('glowny'); l or n.add_css_class('suggested-action'); n.connect('clicked', lambda _x: edytuj(okno)); w = Gtk.Button(label=_('Wczytaj z pliku')); w.add_css_class('glowny'); w.connect('clicked', lambda _x: wczytaj_plik(okno)); b.append(n); b.append(w); v.append(b)
    v.append(etykieta(_('Konto jest na tym komputerze, bez reklam i śledzenia. Możesz je zapisać do pliku albo trzymać zaszyfrowaną kopię we własnej chmurze.'), 'dim-label', wrap=True)); okno.ustaw(v, 780)

def plakietki(okno, v, pary):
    f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=2, max_children_per_line=3, column_spacing=10, row_spacing=10)
    for ik, kol, n, w in pary:
        b = Gtk.Box(spacing=12); b.add_css_class('plakietka'); k = kafelek(ik, kol); b.append(k); t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); t.append(etykieta(str(w), 'plakietka-liczba', ellipsize=Pango.EllipsizeMode.END)); t.append(etykieta(n, 'karta-dol', wrap=True)); b.append(t); c = Gtk.FlowBoxChild(child=b, focusable=False); f.append(c)
    v.append(f)
def strona_profil(okno):
    p = profil.aktywny()
    if not p: strona_logowania(okno); return
    s = profil.stan(p['id']); v = okno.kolumna(); h = Gtk.Box(spacing=20, margin_top=6); okno.przy_szerokosci(lambda w: h.set_orientation(Gtk.Orientation.VERTICAL if w else Gtk.Orientation.HORIZONTAL)); a = awatar(p, 100); a.set_halign(Gtk.Align.START); h.append(a); t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, hexpand=True, valign=Gtk.Align.CENTER)
    g = Gtk.Box(spacing=11); g.append(etykieta(p['nick'], 'tytul-programu', wrap=True)); g.append(Gtk.Label(label=_('Poziom {}').format(s['poziom']), css_classes=['poziom'], valign=Gtk.Align.CENTER)); t.append(g); t.append(Gtk.ProgressBar(fraction=s['ulamek'], margin_top=4)); t.append(etykieta(_('{} pkt · do następnego poziomu brakuje {}').format(s['punkty'], s['do'] - s['punkty']), 'karta-dol', wrap=True))
    b = Adw.WrapBox(child_spacing=8, line_spacing=8, margin_top=6)
    def eksport(_x):
        def koniec(o, r):
            try: profil.eksportuj(p['id'], o.save_finish(r).get_path()); okno.dymki.add_toast(Adw.Toast(title=_('Profil zapisany')))
            except GLib.Error: pass   # anulowano
            except OSError as e: blad(okno, _('Nie udało się zapisać profilu'), str(e))
        Wybor(title=_('Zapisz profil'), initial_name=''.join(c for c in p['nick'] if c.isalnum() or c in ' _-').strip() + '.mistprofil').save(okno, None, koniec)
    def usun(_x):
        d = Adw.AlertDialog(heading=_('Usunąć konto {}?').format(p['nick']), body=_('Znikną osiągnięcia, poziom i zapisany czas. Tego nie da się cofnąć.')); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Usuń')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE); d.connect('response', lambda _d, r: r == 'tak' and (profil.usun(p['id']), okno.konto.odswiez(), okno.pokaz('profil', zapisz=False))); d.present(okno)
    for n, f in ((_('Edytuj'), lambda _x: edytuj(okno, p)), (_('Zapisz do pliku'), eksport), (_('Wyloguj'), lambda _x: (profil.wyloguj(), okno.konto.odswiez(), okno.pokaz('profil', zapisz=False))), (_('Usuń konto'), usun)): x = Gtk.Button(label=n); x.add_css_class('wez'); x.connect('clicked', f); b.append(x)
    t.append(b); h.append(t); v.append(h); zd = [o for o in s['osiagniecia'] if o['kiedy']]; gry = s['liczniki'].get('czas_gier_s', 0)
    plakietki(okno, v, [('trophy-symbolic', 'zolty', _('Osiągnięcia'), f'{len(zd)} / {len(s["osiagniecia"])}'), ('preferences-system-time-symbolic', 'niebieski', _('Czas w programach'), profil.godziny(s['sekundy'])), ('input-gaming-symbolic', 'czerwony', _('Czas w grach'), profil.godziny(gry)), ('x-office-calendar-symbolic', 'zielony', _('Dni z MistOS'), s['liczniki'].get('dni', 0)), ('media-seek-forward-symbolic', 'pomarancz', _('Dni z rzędu'), s['liczniki'].get('seria_teraz', 0)), ('view-app-grid-symbolic', 'fiolet', _('Używane programy'), len(s['czas']))])
    okno.naglowek(v, _('Ostatnio zdobyte') if zd else _('Najbliższe osiągnięcia'), '', 'osiagniecia'); siatka(okno, v, sorted(zd, key=lambda o: -o['kiedy'])[:4] or sorted((o for o in s['osiagniecia'] if not o.get('ukryte')), key=lambda o: -o['ile'] / o['cel'])[:4])
    naj = sorted(s['czas'].items(), key=lambda x: -x[1].get('s', 0))[:6]
    if naj:
        okno.naglowek(v, _('Najczęściej używane')); l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); l.add_css_class('boxed-list'); v.append(l)
        for i, c in naj: l.append(okno.rzad(i, c['n'], profil.godziny(c.get('s', 0)) + ' · ' + kiedy_uzyty(c.get('o'))))
    okno.ustaw(v, 900)
def kiedy_uzyty(t):
    if not t: return _('jeszcze nieużywany')
    d = GLib.DateTime.new_from_unix_local(int(t)); n = GLib.DateTime.new_now_local(); r = (GLib.Date.new_dmy(n.get_day_of_month(), n.get_month(), n.get_year()).get_julian() - GLib.Date.new_dmy(d.get_day_of_month(), d.get_month(), d.get_year()).get_julian()); return _('dzisiaj') if r <= 0 else _('wczoraj') if r == 1 else d.format('%-d %B') if r < 300 else d.format('%-d %B %Y')
def siatka(okno, v, lista):
    f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=1, max_children_per_line=2, column_spacing=10, row_spacing=10, valign=Gtk.Align.START); v.append(f)
    for o in lista:
        ma, tajne = bool(o['kiedy']), o.get('ukryte') and not o['kiedy']; b = Gtk.Box(spacing=13); b.set_size_request(290, -1); b.add_css_class('osiagniecie'); ma or b.add_css_class('zamkniete'); k = kafelek('dialog-question-symbolic' if tajne else o['ikona'], o['kolor']); k.set_pixel_size(24); b.append(k)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER); g = Gtk.Box(spacing=8); g.append(etykieta(_('Ukryte osiągnięcie') if tajne else o['nazwa'], 'karta-nazwa', hexpand=True, wrap=True)); g.append(etykieta(f'+{o["punkty"]}', 'punkty', valign=Gtk.Align.START)); t.append(g); t.append(etykieta(_('Korzystaj z systemu, żeby je odkryć') if tajne else o['opis'], 'karta-opis', wrap=True))
        if ma: t.append(etykieta(_('Zdobyte: {}').format(kiedy_uzyty(o['kiedy'])), 'karta-dol'))
        elif o['cel'] > 1 and not tajne: q = Gtk.Box(spacing=9, margin_top=3); q.append(Gtk.ProgressBar(fraction=o['ile'] / o['cel'], hexpand=True, valign=Gtk.Align.CENTER)); q.append(etykieta(f'{int(o["ile"])} / {o["cel"]}', 'karta-dol')); t.append(q)
        b.append(t); f.append(Gtk.FlowBoxChild(child=b, focusable=False))
    return f
def okladka(g, sz, wys):
    from gi.repository import GdkPixbuf
    try:
        b = GdkPixbuf.Pixbuf.new_from_file(g['okladka']) if g['okladka'] else None; o = Gtk.Overlay(child=Gtk.Box(width_request=sz, height_request=wys), overflow=Gtk.Overflow.HIDDEN, css_classes=['okladka-gry'], valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER) if b else None
        if b: k = max(sz * 2 / b.get_width(), wys * 2 / b.get_height()); o.add_overlay(Gtk.Picture(paintable=Gdk.Texture.new_for_pixbuf(b.scale_simple(max(1, round(b.get_width() * k)), max(1, round(b.get_height() * k)), GdkPixbuf.InterpType.BILINEAR)), content_fit=Gtk.ContentFit.COVER)); return o
    except GLib.Error: pass   # uszkodzony obrazek: zwykla ikona
    k = kafelek('input-gaming-symbolic', 'niebieski'); k.set_pixel_size(26); k.set_size_request(sz, sz); return k
def z_gier(okno, m):
    """Osiagniecia z gier Steam; pliki czytaja sie w tle, bo biblioteka moze miec setki gier."""
    import threading, steam_gry as S; kr = Adw.Spinner(width_request=32, height_request=32, margin_top=30, halign=Gtk.Align.CENTER); m.append(kr)
    def pokaz(gry):
        if kr.get_parent() is not m: return
        m.remove(kr); z = [g for g in gry if g['wszystkie']]
        if not gry:
            s = Adw.StatusPage(icon_name='input-gaming-symbolic', title=_('Brak gier ze Steam') if S.jest() else _('Tu pojawią się osiągnięcia z gier'), description=_('Zaloguj się w Steam i zainstaluj grę. Osiągnięcia pokażą się po otwarciu jej strony w bibliotece Steam.')); b = Gtk.Button(label=_('Otwórz Steam') if S.jest() else _('Zainstaluj Steam'), halign=Gtk.Align.CENTER, css_classes=['pill', 'suggested-action']); b.connect('clicked', lambda _x: subprocess.Popen(['sh', '-c', 'command -v steam >/dev/null && exec steam || exec flatpak run com.valvesoftware.Steam'], start_new_session=True) if S.jest() else okno.otworz('com.valvesoftware.Steam')); s.set_child(b); m.append(s); return
        plakietki(okno, m, [('trophy-symbolic', 'zolty', _('Osiągnięcia w grach'), f"{sum(g['zdobyte'] for g in z)} / {sum(g['wszystkie'] for g in z)}"), ('starred-symbolic', 'fiolet', _('Gry ukończone w 100%'), sum(g['zdobyte'] == g['wszystkie'] for g in z)), ('preferences-system-time-symbolic', 'niebieski', _('Czas w grach Steam'), profil.godziny(60 * sum(g['minuty'] for g in gry)))]); l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list']); m.append(l)
        for g in gry:
            r = Adw.ActionRow(title=GLib.markup_escape_text(g['nazwa']), subtitle=GLib.markup_escape_text(profil.godziny(g['minuty'] * 60) + (' · ' + kiedy_uzyty(g['ostatnio']) if g['ostatnio'] else '')), activatable=bool(g['lista'])); r.add_prefix(okladka(g, 40, 56)); q = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, valign=Gtk.Align.CENTER, width_request=150)
            if g['wszystkie']: q.append(etykieta(f"{g['zdobyte']} / {g['wszystkie']}", 'karta-dol', halign=Gtk.Align.END)); q.append(Gtk.ProgressBar(fraction=min(1, g['zdobyte'] / g['wszystkie'])))
            else: q.append(etykieta(_('Bez osiągnięć'), 'karta-dol', halign=Gtk.Align.END))
            r.add_suffix(q); g['lista'] and r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _x, g=g: jedna_gra(okno, g)); l.append(r)
        m.append(etykieta(_('Dane pochodzą z plików Steam na tym komputerze. Lista odświeża się, gdy otworzysz stronę gry w bibliotece Steam.'), 'karta-dol', wrap=True))
    def praca(): w = S.gry(); na_okno(lambda: pokaz(w) and False)
    threading.Thread(target=praca, daemon=True).start()
def jedna_gra(okno, g):
    d = Adw.Dialog(title=g['nazwa'], content_width=620, content_height=640); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_start=18, margin_end=18, margin_top=6, margin_bottom=20); h = Gtk.Box(spacing=16); h.append(okladka(g, 74, 110)); t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER, hexpand=True); t.append(etykieta(g['nazwa'], 'title-2', wrap=True)); t.append(etykieta(_('Zdobyte: {} z {}').format(g['zdobyte'], g['wszystkie']) + ' · ' + profil.godziny(g['minuty'] * 60), 'dim-label')); t.append(Gtk.ProgressBar(fraction=min(1, g['zdobyte'] / max(1, g['wszystkie'])))); h.append(t); v.append(h); l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list']); v.append(l)
    for o in g['lista']:
        op = _('Ukryte osiągnięcie') if o['ukryte'] else o['opis']; dol = [_('Zdobyte: {}').format(kiedy_uzyty(o['kiedy']))] if o['ma'] and o['kiedy'] else []; o['procent'] and dol.append(_('Ma je {}% graczy').format(f"{o['procent']:.1f}".replace('.', ','))); r = Adw.ActionRow(title=GLib.markup_escape_text(o['nazwa']), subtitle=GLib.markup_escape_text('\n'.join(x for x in (op, ' · '.join(dol)) if x))); r.add_prefix(kafelek('trophy-symbolic', 'zolty' if o['ma'] else 'szary'))
        if o['postep'] and not o['ma']: r.add_suffix(etykieta(f"{o['postep'][0]:g} / {o['postep'][1]:g}", 'karta-dol', valign=Gtk.Align.CENTER))
        l.append(r)
    w = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=v, hscrollbar_policy=Gtk.PolicyType.NEVER)); w.add_top_bar(Adw.HeaderBar()); d.set_child(w); d.present(okno)
def strona_osiagniecia(okno):
    p = profil.aktywny()
    if not p: strona_logowania(okno); return
    s = profil.stan(p['id']); w = s['osiagniecia']; zd = [o for o in w if o['kiedy']]; v = okno.kolumna(); okno.naglowek(v, _('Osiągnięcia'), _('Zdobyte: {} z {} · {} pkt').format(len(zd), len(w), sum(o['punkty'] for o in zd)), glowny=True); pas = Gtk.ProgressBar(fraction=len(zd) / max(1, len(w))); v.append(pas)
    r = Adw.WrapBox(child_spacing=8, line_spacing=8); v.append(r); m = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); v.append(m); przy = {}
    def uloz(k):
        for n, b in przy.items(): b.set_active(n == k)
        while m.get_first_child(): m.remove(m.get_first_child())
        pas.set_visible(k != 'gry')
        if k == 'gry': z_gier(okno, m); return
        for g, n in profil.spis()[1]:
            l = [o for o in w if o['grupa'] == g and (k == 'wszystkie' or bool(o['kiedy']) == (k == 'zdobyte'))]
            if l: m.append(etykieta(f'{n}', 'dzial', margin_top=6)); siatka(okno, m, sorted(l, key=lambda o: not o['kiedy']))
        if not m.get_first_child(): m.append(etykieta(_('Tu jeszcze nic nie ma.'), 'dim-label'))
    for k, n in (('gry', _('Z gier')), ('wszystkie', 'MistOS'), ('zdobyte', _('Zdobyte')), ('reszta', _('Do zdobycia'))): b = Gtk.ToggleButton(label=n); b.add_css_class('zakladka'); b.connect('clicked', lambda _x, k=k: uloz(k)); przy[k] = b; r.append(b)
    import steam_gry; uloz('gry' if steam_gry.jest() else 'wszystkie'); okno.ustaw(v, 900)
