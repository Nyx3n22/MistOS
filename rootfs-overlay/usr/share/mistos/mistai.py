#!/usr/bin/python3
"""MistAI: osobna aplikacja z lokalnym asystentem. Rozmowy i modele zostaja na tym komputerze."""
import json, math, os, random, re, shutil, subprocess, sys, threading, time
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import obrazy as O
import silnik_ai
import profil
import styl
import zalaczniki as Z
import ustawienia as U
from tlumaczenia import _, EN
from wspolne import LEKKO, SLABY, blad, kafelek, na_okno, tekst, Wybor

PL = EN is None
ROZMOWY = os.path.join(GLib.get_user_data_dir(), 'mistos', 'ai', 'rozmowy')
USTAW = os.path.join(GLib.get_user_config_dir(), 'mistos', 'mistai.json')
POGOTOWIE = 1 if SLABY else 60 if silnik_ai.pamiec_gb() < 11 else 10 * 60   # tyle sekund po zamknieciu okna model czeka w pamieci; przy malej pamieci krotko, zeby nie dlawic innych programow

MOTYWY = {  # nazwa: (opis, ciemny, tlo, dymek uzytkownika, dymek asystenta, akcent)
    'system': ('Jak system', None, '', '', '', ''),
    'mgla': ('Mgła', True, 'linear-gradient(165deg, #0b1f29, #123b44 60%, #1c5a5c)', 'linear-gradient(135deg, #2fb5aa, #3b82e6)', 'rgba(255,255,255,.10)', '#5fe0d4'),
    'ocean': ('Ocean', True, 'linear-gradient(165deg, #04142f, #0b3a6b 65%, #1178a8)', 'linear-gradient(135deg, #2f8cff, #3ad0e8)', 'rgba(255,255,255,.10)', '#6cc8ff'),
    'neon': ('Neon', True, 'linear-gradient(165deg, #14062b, #3b0f5e 60%, #7a1a70)', 'linear-gradient(135deg, #ff4fa3, #9b5cff)', 'rgba(255,255,255,.10)', '#ff86c4'),
    'zachod': ('Zachód', True, 'linear-gradient(165deg, #2a1330, #6b2a45 60%, #b4553c)', 'linear-gradient(135deg, #ff8a4f, #ff5f7e)', 'rgba(255,255,255,.12)', '#ffb37f'),
    'las': ('Las', True, 'linear-gradient(165deg, #0a1f18, #17452f 60%, #2d6b45)', 'linear-gradient(135deg, #43b06a, #2a9c9a)', 'rgba(255,255,255,.10)', '#8fe0a4'),
    'noc': ('Noc', True, '#000000', '#2b2f38', '#14161b', '#9fb4ff'),
    'papier': ('Papier', False, 'linear-gradient(165deg, #fbf6ea, #f3e8d2)', 'linear-gradient(135deg, #c9874a, #b0653a)', '#fffdf7', '#a45a2a'),
    'cukierek': ('Cukierek', False, 'linear-gradient(165deg, #ffe9f3, #e6e4ff 60%, #d9f3ff)', 'linear-gradient(135deg, #ff7ab3, #8f7bff)', 'rgba(255,255,255,.85)', '#b0479a'),
    'snieg': ('Śnieg', False, 'linear-gradient(165deg, #ffffff, #eaf3f7)', 'linear-gradient(135deg, #2a9c9a, #3584e4)', '#ffffff', '#1f7f8c'),
}
ZACHETY = [  # (ikona, kolor, tytul, pytanie albo None, gdy tytul jest pytaniem, pora dnia: r - rano, d - dzien, w - wieczor, puste - zawsze)
    ('preferences-desktop-wallpaper-symbolic', 'morski', 'Jak zmienić tapetę?', None, ''), ('network-wireless-symbolic', 'niebieski', 'Jak połączyć się z Wi-Fi?', None, ''), ('power-profile-performance-symbolic', 'czerwony', 'Mój komputer działa wolno. Co sprawdzić?', None, ''), ('list-add-symbolic', 'zielony', 'Jak zainstalować program?', None, ''),
    ('camera-photo-symbolic', 'roz', 'Jak zrobić zrzut ekranu?', None, ''), ('media-record-symbolic', 'czerwony', 'Jak nagrać ekran?', None, ''), ('input-gaming-symbolic', 'fiolet', 'Jak otworzyć nakładkę w grze?', None, ''), ('printer-symbolic', 'szary', 'Jak dodać drukarkę?', None, ''), ('bluetooth-active-symbolic', 'niebieski', 'Jak podłączyć słuchawki Bluetooth?', None, ''),
    ('mail-unread-symbolic', 'pomarancz', 'Napisz uprzejmy e-mail', 'Pomóż mi napisać uprzejmy e-mail. Najpierw zapytaj, do kogo jest i w jakiej sprawie.', ''), ('accessories-dictionary-symbolic', 'fiolet', 'Wytłumacz mi trudny temat', 'Chcę zrozumieć trudny temat. Zapytaj, jaki, a potem wytłumacz go prosto, z przykładem.', ''), ('x-office-document-symbolic', 'niebieski', 'Popraw mój tekst', 'Poprawisz mój tekst? Poproś mnie, żebym go wkleił.', ''),
    ('utilities-terminal-symbolic', 'szary', 'Napisz kod w Pythonie', 'Napisz krótki program w Pythonie, który losuje liczbę i każe mi ją zgadnąć. Dodaj komentarze.', ''), ('text-x-script-symbolic', 'niebieski', 'Zrób prostą stronę WWW', 'Napisz prostą stronę HTML o moim hobby. Najpierw zapytaj, jakie to hobby.', ''), ('x-office-spreadsheet-symbolic', 'zielony', 'Tabela wydatków', 'Zrób tabelę miesięcznych wydatków jako plik .xlsx: kategoria, plan, wydane, różnica.', ''),
    ('starred-symbolic', 'zolty', 'Pomysły na weekend', 'Podaj 5 pomysłów na tani i ciekawy weekend.', ''), ('applications-games-symbolic', 'roz', 'Zagrajmy w 20 pytań', 'Zagrajmy w 20 pytań: ja myślę o rzeczy, a Ty zadajesz pytania na tak lub nie. Zacznij.', ''), ('document-edit-symbolic', 'zielony', 'Wymyśl opowiadanie', 'Napisz krótkie opowiadanie o lesie we mgle, z zaskakującym końcem.', 'dw'), ('face-smile-symbolic', 'pomarancz', 'Opowiedz ciekawostkę', 'Opowiedz mi jedną ciekawostkę o kosmosie w kilku zdaniach.', ''),
    ('preferences-desktop-locale-symbolic', 'morski', 'Naucz mnie angielskiego', 'Naucz mnie 5 przydatnych zwrotów po angielsku, z wymową i przykładem.', ''), ('view-list-symbolic', 'niebieski', 'Zrób mi quiz', 'Zrób mi quiz z 5 pytań z wiedzy ogólnej. Zadawaj po jednym i mów, czy odpowiedź jest dobra.', ''), ('emblem-favorite-symbolic', 'czerwony', 'Życzenia urodzinowe', 'Napisz ciepłe życzenia urodzinowe. Najpierw zapytaj, dla kogo.', ''), ('x-office-presentation-symbolic', 'pomarancz', 'Plan prezentacji', 'Pomóż mi ułożyć plan prezentacji na 5 slajdów. Zapytaj o temat.', ''),
    ('dialog-question-symbolic', 'fiolet', 'Pomóż mi wybrać', 'Pomóż mi podjąć decyzję. Zapytaj, między czym wybieram, a potem porównaj plusy i minusy.', ''), ('audio-x-generic-symbolic', 'roz', 'Lista piosenek na podróż', 'Zaproponuj 10 znanych piosenek na długą podróż samochodem, różne gatunki.', ''), ('media-tape-symbolic', 'fiolet', 'Film na dziś', 'Poleć mi 3 filmy na wieczór. Najpierw zapytaj, jaki mam nastrój.', 'w'), ('weather-clear-symbolic', 'zolty', 'Dobry początek dnia', 'Podaj 5 prostych rzeczy, które pomogą mi dobrze zacząć dzień.', 'r'),
    ('x-office-calendar-symbolic', 'czerwony', 'Zaplanuj mój dzień', 'Pomóż mi zaplanować dzień. Najpierw zapytaj, co mam do zrobienia i ile mam czasu.', 'r'), ('object-select-symbolic', 'zielony', 'Lista zadań na jutro', 'Pomóż mi ułożyć listę zadań na jutro. Zapytaj, co jest najważniejsze.', 'w'), ('weather-clear-night-symbolic', 'niebieski', 'Jak lepiej zasnąć?', 'Podaj kilka prostych sposobów, żeby łatwiej zasnąć.', 'w'), ('accessories-calculator-symbolic', 'szary', 'Policz to ze mną', 'Pomożesz mi z zadaniem z matematyki? Poproś o treść i tłumacz krok po kroku.', 'd'),
    ('applications-science-symbolic', 'morski', 'Doświadczenie w domu', 'Zaproponuj bezpieczne doświadczenie, które zrobię w domu, i wytłumacz, dlaczego działa.', 'd'), ('user-available-symbolic', 'zielony', 'Przećwicz rozmowę o pracę', 'Udawaj rekrutera i przećwicz ze mną rozmowę o pracę. Zadawaj po jednym pytaniu. Najpierw zapytaj, o jakie stanowisko chodzi.', 'd'), ('document-new-symbolic', 'niebieski', 'Napisz CV', 'Pomóż mi napisać CV jako plik .docx. Pytaj o potrzebne rzeczy po kolei.', 'd'), ('mark-location-symbolic', 'pomarancz', 'Zaplanuj wycieczkę', 'Zaplanuj ze mną jednodniową wycieczkę. Najpierw zapytaj, skąd jadę i co lubię.', ''),
    ('face-laugh-symbolic', 'zolty', 'Powiedz żart', 'Opowiedz mi krótki, śmieszny żart.', ''), ('applications-graphics-symbolic', 'roz', 'Pomysł na rysunek', 'Podaj mi 5 nietypowych pomysłów na rysunek.', ''), ('system-search-symbolic', 'szary', 'Jak działa procesor?', 'Wytłumacz prosto, jak działa procesor w komputerze.', ''), ('security-high-symbolic', 'zielony', 'Mocne hasło, które zapamiętam', 'Wytłumacz, jak wymyślić mocne hasło, które łatwo zapamiętać.', ''), ('applications-games-symbolic', 'fiolet', 'Wymyśl grę', 'Wymyśl ze mną prostą grę komputerową: zasady, bohater i pierwszy poziom.', ''),
]
def zachety(ile=6):
    """Propozycje pasujace do pory dnia, za kazdym razem inne niz ostatnio."""
    h = time.localtime().tm_hour; pora = 'r' if 5 <= h < 11 else 'd' if h < 18 else 'w'; byly = wczytaj().get('zachety', []); pas = [x for x in ZACHETY if (not x[4] or pora in x[4]) and (shutil.which('lpstat') or x[0] != 'printer-symbolic')]
    nowe = [x for x in pas if x[2] not in byly]; nowe = nowe if len(nowe) >= ile else pas; tej = [x for x in nowe if x[4]]; w = random.sample(tej, min(2, len(tej))); w += random.sample([x for x in nowe if x not in w], ile - len(w)); random.shuffle(w); zapisz(zachety=(byly + [x[2] for x in w])[-24:]); return w
INACZEJ = (  # menu pod odpowiedzia: (napis, ikona, wskazowka dla modelu)
    ('Dłuższa', 'mistos-dluzej-symbolic', 'Napisz tę odpowiedź jeszcze raz, dokładniej i około dwa razy dłużej.'), ('Krótsza', 'mistos-krocej-symbolic', 'Napisz tę odpowiedź jeszcze raz, najwyżej w dwóch zdaniach.'), ('Prostszym językiem', 'face-smile-symbolic', 'Napisz tę odpowiedź jeszcze raz bardzo prostymi słowami, jak dla dziecka.'),
    ('Z przykładem', 'dialog-information-symbolic', 'Napisz tę odpowiedź jeszcze raz i dodaj konkretny przykład.'), ('W punktach', 'view-list-symbolic', 'Napisz tę odpowiedź jeszcze raz jako krótką listę punktów.'), ('Bardziej oficjalna', 'x-office-document-symbolic', 'Napisz tę odpowiedź jeszcze raz oficjalnym, uprzejmym językiem.'))
ZLE = (('Za długa', 'Napisz tę odpowiedź jeszcze raz, znacznie krócej.'), ('Za krótka', 'Napisz tę odpowiedź jeszcze raz, dokładniej.'), ('Nieprawdziwa', 'W tej odpowiedzi jest błąd. Sprawdź ją i napisz poprawnie. Jeśli czegoś nie wiesz, powiedz to.'), ('Nie o to chodziło', 'Ta odpowiedź nie dotyczy mojego pytania. Przeczytaj je jeszcze raz i odpowiedz na temat.'), ('Słaba polszczyzna' if PL else 'Poor language', 'Napisz tę odpowiedź jeszcze raz poprawną, naturalną polszczyzną.' if PL else 'Write this answer again in correct, natural language.'))

STYL = '''
@keyframes ai-wjazd { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
@keyframes ai-puls { 0%, 100% { opacity: .45; } 50% { opacity: 1; } }
window.ai headerbar, window.ai toolbarview, window.ai .content-pane, window.ai navigation-view-page, window.ai scrolledwindow, window.ai .navigation-sidebar { background: transparent; box-shadow: none; }
window.ai .sidebar-pane { background: alpha(currentColor, .045); }
.ai .dymek { padding: 11px 16px; border-radius: 19px; font-size: 15px; animation: ai-wjazd 220ms ease-out both; }
.ai .dymek-ja { color: #fff; border-bottom-right-radius: 6px; } .ai .dymek-ai { border-bottom-left-radius: 6px; }
.ai .mysli { animation: ai-puls 1.2s ease-in-out infinite; }
.ai .kod { background: #1b1b1e; color: #ececf0; border-radius: 12px; padding: 8px 14px 12px; } .ai .kod label { font-family: 'Ubuntu Sans Mono', monospace; font-size: 13.5px; color: #ececf0; } .ai .kod button { color: #ececf0; }
.ai .pytanie { border-radius: 99px; padding: 8px 20px; font-size: 15px; min-height: 30px; background: alpha(currentColor, .07); border: 1px solid alpha(currentColor, .10); }
.ai .chip { border-radius: 99px; padding: 5px 14px; font-weight: 500; font-size: 13px; background: alpha(currentColor, .07); animation: ai-wjazd 220ms ease-out both; } .ai .chip:hover { background: alpha(currentColor, .14); }
.ai .zacheta { border-radius: 16px; padding: 12px 14px; font-weight: 500; background: alpha(currentColor, .055); animation: ai-wjazd 260ms ease-out both; } .ai .zacheta:hover { background: alpha(currentColor, .11); }
.ai .powitanie { font-size: 31px; font-weight: 700; letter-spacing: -.7px; }
.ai .rozmowa { border-radius: 9px; margin: 1px 8px; } .ai .rozmowa label { font-weight: 500; }
.ai .urywek { font-size: 13px; } .ai .stan { font-size: 13px; font-weight: 600; } .ai .budzi { animation: ai-puls 1s ease-in-out infinite; }
@keyframes ai-serce { 0% { transform: scale(.6); } 60% { transform: scale(1.25); } 100% { transform: none; } }
.ai .karta-pliku { border-radius: 15px; padding: 11px 13px; background: alpha(currentColor, .07); border: 1px solid alpha(currentColor, .09); } .ai .podglad-pliku { font-family: 'Ubuntu Sans Mono', monospace; font-size: 13px; opacity: .75; }
.ai .zal { border-radius: 13px; padding: 5px 7px 5px 9px; background: alpha(currentColor, .08); font-size: 13px; animation: ai-wjazd 180ms ease-out both; } .ai .zal picture, .ai .obraz { border-radius: 12px; }
.ai .male > button.wybrane, .ai .male > menubutton.wybrane > button { opacity: 1; color: var(--accent-color); animation: ai-serce 260ms ease-out; } .ai .plus > button { min-width: 48px; min-height: 48px; padding: 0; border-radius: 99px; background: alpha(currentColor, .07); }
.ai .male > button, .ai .male > menubutton > button { min-height: 28px; min-width: 28px; padding: 2px 5px; opacity: .6; } .ai .male > button:hover, .ai .male > menubutton > button:hover { opacity: 1; }
.probka { min-width: 118px; min-height: 70px; border-radius: 13px; border: 1px solid alpha(currentColor, .12); } .probka-d { min-height: 13px; border-radius: 9px; }
.motyw-ai { padding: 6px; border-radius: 18px; } .motyw-ai:checked { box-shadow: 0 0 0 2px var(--accent-bg-color); }
.t-system .dymek-ja, .p-system .d-ja { background: var(--accent-bg-color); } .t-system .dymek-ja { color: var(--accent-fg-color); } .t-system .dymek-ai, .p-system .d-ai { background: alpha(currentColor, .075); } .p-system { background: var(--window-bg-color); }
.t-system .akcent { color: alpha(currentColor, .6); } .t-system .rozmowa:selected { background: alpha(currentColor, .11); color: inherit; } .t-system .wyslij { background: var(--accent-bg-color); color: var(--accent-fg-color); }
''' + ''.join(f'''
window.ai.t-{n} {{ background: {tlo}; color: {'#f2fbfb' if c else '#1d2b30'}; }} .t-{n} .dymek-ja, .p-{n} .d-ja {{ background: {ja}; }} .t-{n} .dymek-ai, .p-{n} .d-ai {{ background: {ai}; }} .p-{n} {{ background: {tlo}; }}
.t-{n} .akcent {{ color: {ak}; }} .t-{n} .rozmowa:selected {{ background: alpha({ak}, .24); color: inherit; }} .t-{n} .wyslij {{ background: {ja}; color: #fff; }}''' for n, (_o, c, tlo, ja, ai, ak) in MOTYWY.items() if n != 'system')

if LEKKO: STYL += '.ai .mysli, .ai .budzi, .ai .chip, .ai .zacheta { animation: none; }'   # bez karty graficznej ciagla animacja zabiera procesor pisaniu i modelowi

def wczytaj():
    try: return json.load(open(USTAW, encoding='utf-8'))
    except (OSError, ValueError): return {}
def zapisz(**k):
    d = {**wczytaj(), **k}; os.makedirs(os.path.dirname(USTAW), exist_ok=True)
    with open(USTAW, 'w', encoding='utf-8') as f: json.dump(d, f)
def wersja():
    try: return open('/usr/share/mistos/wersja', encoding='utf-8').read().strip()
    except OSError: return ''
def ozdob(t):
    """Prosty Markdown, ktory modele i tak wstawiaja, na bezpieczny Pango markup."""
    t = GLib.markup_escape_text(t); t = re.sub(r'(?m)^#{1,4}\s+(.+)$', r'<b>\1</b>', t); t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t); t = re.sub(r'(?<!\*)\*([^*\n]+)\*(?!\*)', r'<i>\1</i>', t); t = re.sub(r'`([^`\n]+)`', r'<tt>\1</tt>', t); return re.sub(r'(?m)^(\s*)[-*]\s+', r'\1•  ', t)

def pobrane(): return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or GLib.get_home_dir()
class KartaPliku(Gtk.Box):
    """Plik przygotowany przez model: podglad i zapis w wybranym formacie. Do Pobranych trafia dopiero po kliknieciu."""
    def __init__(self, nazwa):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=9, css_classes=['karta-pliku']); self.nazwa = Z.bezpieczna(nazwa); self.tresc = ''; self.gotowe = False; self.zapisany = None
        r = Gtk.Box(spacing=11); r.append(Gtk.Image(gicon=Gio.content_type_get_icon(Gio.content_type_guess(self.nazwa, None)[0]), pixel_size=38)); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True); v.append(Gtk.Label(label=self.nazwa, xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE, css_classes=['heading'])); self.op = Gtk.Label(label=_('Piszę…'), xalign=0, css_classes=['caption', 'dim-label']); v.append(self.op); r.append(v); self.append(r)
        self.b_ot = Gtk.Button(label=_('Otwórz'), valign=Gtk.Align.CENTER, sensitive=False); self.b_za = Gtk.Button(label=_('Zapisz'), valign=Gtk.Align.CENTER, sensitive=False, css_classes=['suggested-action']); self.b_ot.connect('clicked', lambda _x: self.zapisz(True)); self.b_za.connect('clicked', lambda _x: self.zapisz()); r.append(self.b_ot); r.append(self.b_za)
        self.pod = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, lines=5, wrap=True, wrap_mode=Pango.WrapMode.CHAR, css_classes=['podglad-pliku']); self.append(self.pod); self.obr = None
    def set_text(self, t):
        if t == self.tresc: return
        self.tresc = t; self.pod.set_text('\n'.join(t.splitlines()[:5])); self.op.set_label(_('Wiersze: {}').format(len(t.splitlines())))
    def koniec(self):
        """Model skonczyl pisac: mozna zapisac, a rysunek SVG widac od razu."""
        if self.gotowe or not self.tresc: return
        self.gotowe = True; self.b_ot.set_sensitive(True); self.b_za.set_sensitive(True)
        if self.nazwa.endswith('.svg'):
            try: self.obr = Gtk.Picture(paintable=Gdk.Texture.new_from_bytes(GLib.Bytes.new(Z.svg(self.tresc).encode())), height_request=230, content_fit=Gtk.ContentFit.CONTAIN); self.pod.set_visible(False); self.append(self.obr)
            except GLib.Error: pass   # niedokonczony rysunek zostaje tekstem
    def zapisz(self, otworz=False):
        if self.zapisany and os.path.exists(self.zapisany): (self.otworz if otworz else self.pokaz)(); return
        c = Z.wolna(pobrane(), self.nazwa); self.b_ot.set_sensitive(False); self.b_za.set_sensitive(False); self.op.set_label(_('Zapisuję…')); t = self.tresc
        def praca():
            try: Z.zapisz(t, c); e = None
            except (OSError, Z.Blad, subprocess.SubprocessError, GLib.Error, ValueError) as x: e = str(x)
            na_okno(lambda: po(e) and False)
        def po(e):
            self.b_ot.set_sensitive(True); self.b_za.set_sensitive(True)
            if e: self.op.set_label(e); return
            self.zapisany = c; self.op.set_label(_('Zapisano w Pobranych')); self.b_za.set_label(_('Pokaż')); self.b_za.remove_css_class('suggested-action'); otworz and self.otworz()
        threading.Thread(target=praca, daemon=True).start()
    def otworz(self): Gtk.FileLauncher(file=Gio.File.new_for_path(self.zapisany)).launch(self.get_root(), None, None)
    def pokaz(self): Gtk.FileLauncher(file=Gio.File.new_for_path(self.zapisany)).open_containing_folder(self.get_root(), None, None)

class Dymek(Gtk.Box):
    """Wypowiedz: tekst, bloki kodu z kopiowaniem, gotowe pliki, zdjecia i zalaczniki."""
    def __init__(self, kto): super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=9, halign=Gtk.Align.END if kto == 'ja' else Gtk.Align.START); self.kto = kto; self.t = None; self.czesci = []; self.add_css_class('dymek'); self.add_css_class('dymek-' + kto)
    def zalaczniki(self, zal):
        for x in zal or []:
            if x.get('obrazy'):
                r = Gtk.Box(spacing=6, halign=Gtk.Align.END); [r.append(Gtk.Picture(file=Gio.File.new_for_path(o), css_classes=['obraz'], content_fit=Gtk.ContentFit.COVER, width_request=230 if len(x['obrazy']) == 1 else 92, height_request=170 if len(x['obrazy']) == 1 else 70, overflow=Gtk.Overflow.HIDDEN)) for o in x['obrazy'][:6] if os.path.exists(o)]; self.append(r)
            if x['rodzaj'] != 'obraz': r = Gtk.Box(spacing=9); r.append(Gtk.Image(gicon=Gio.content_type_get_icon(Gio.content_type_guess(x['nazwa'], None)[0]), pixel_size=26)); r.append(Gtk.Label(label=x['nazwa'] + (f' ({_("fragment")})' if x.get('skrocony') else ''), ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=34)); self.append(r)
    def obraz(self, p, opis=''):
        """Narysowany obraz z przyciskami."""
        self.append(Gtk.Picture(file=Gio.File.new_for_path(p), css_classes=['obraz'], width_request=380, height_request=380, content_fit=Gtk.ContentFit.CONTAIN, overflow=Gtk.Overflow.HIDDEN, tooltip_text=opis)); r = Gtk.Box(spacing=8)
        def zapisz(b): c = Z.wolna(pobrane(), re.sub(r'[^\w -]', '', opis)[:40].strip() + '.png' if opis else 'obraz.png'); shutil.copyfile(p, c); b.set_label(_('Zapisano w Pobranych')); b.set_sensitive(False)
        def tapeta(b): os.makedirs(k := os.path.join(GLib.get_user_data_dir(), 'backgrounds'), exist_ok=True); c = os.path.join(k, os.path.basename(p)); shutil.copyfile(p, c); U.ustaw_tapete(c); b.set_sensitive(False)
        for t, f in ((_('Zapisz'), zapisz), (_('Otwórz'), lambda _b: Gtk.FileLauncher(file=Gio.File.new_for_path(p)).launch(self.get_root(), None, None)), (_('Ustaw jako tapetę'), tapeta)): b = Gtk.Button(label=t, css_classes=['chip']); b.connect('clicked', f); r.append(b)
        self.append(r)
    def koniec(self): [c[2].koniec() for c in self.czesci if c[0] == 'f']
    def czeka(self, t):
        """Kropki i krotki opis tego, co sie dzieje, dopoki nie ma pierwszego slowa."""
        if not getattr(self, 'kr', None): self.kr = Gtk.Box(spacing=10); self.kr.append(Kropki()); self.kr.op = Gtk.Label(css_classes=['dim-label']); self.kr.append(self.kr.op); self.append(self.kr)
        self.kr.op.set_label(t); self.kr.op.set_visible(bool(t))
    def ustaw(self, t, pisze=False):
        if getattr(self, 'kr', None): self.remove(self.kr); self.kr = None
        if (t, pisze) == self.t: return
        self.t = (t, pisze); cz = re.split(r'```([^\n`]*)\n?(.*?)(?:```|$)', t, flags=re.S) if '```' in t and self.kto == 'ai' else [t]; nowe = []
        for i in range(0, len(cz), 3):
            if cz[i].strip() or len(cz) == 1: nowe.append(('t', cz[i].strip('\n')))
            if i + 2 < len(cz): j = cz[i + 1].strip(); nowe.append(('f', cz[i + 2].rstrip(), j[5:].strip()) if j.lower().startswith('file:') and j[5:].strip() else ('k', cz[i + 2].rstrip(), j))
        uklad = [n[0] + (n[2] if n[0] == 'f' else '') for n in nowe]; stare = [c[3] for c in self.czesci]
        if uklad != stare:   # wspolny poczatek zostaje, budujemy tylko to, co doszlo
            ile = next((k for k, (a, b) in enumerate(zip(uklad, stare)) if a != b), min(len(uklad), len(stare)))
            for c in self.czesci[ile:]: self.remove(c[1])
            del self.czesci[ile:]
            for n, u in list(zip(nowe, uklad))[ile:]:
                if n[0] == 'f': l = w = KartaPliku(n[2])
                elif n[0] == 't' and self.kto == 'ai': l = w = Tekst()
                else:
                    l = Gtk.Label(wrap=n[0] == 't', wrap_mode=Pango.WrapMode.WORD_CHAR, xalign=0, selectable=True, max_width_chars=68 if n[0] == 't' else -1, natural_wrap_mode=Gtk.NaturalWrapMode.WORD); l.set_focusable(False)
                if n[0] == 't' and self.kto == 'ai': pass
                elif n[0] == 't': w = l
                elif n[0] == 'k':
                    w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); w.add_css_class('kod'); g = Gtk.Box(); j = Gtk.Label(label=n[2] or _('kod'), xalign=0, hexpand=True); j.add_css_class('dim-label'); g.append(j)
                    def zapisz(_x, l=l, j=n[2]):
                        c = Z.wolna(pobrane(), 'program.' + Z.KONCOWKI.get(j.lower(), 'txt'))
                        try: Z.zapisz(l.get_text(), c); self.get_root().dymki.add_toast(Adw.Toast(title=_('Zapisano w Pobranych') + ': ' + os.path.basename(c), timeout=3))
                        except OSError as e: blad(self, _('Nie udało się zapisać'), str(e))
                    for ik, op, f in (('document-save-symbolic', _('Zapisz jako plik'), zapisz), ('edit-copy-symbolic', _('Kopiuj'), lambda _x, l=l: self.get_clipboard().set(l.get_text()))): k = Gtk.Button(icon_name=ik, tooltip_text=op); k.add_css_class('flat'); k.connect('clicked', f); g.append(k)
                    w.append(g); w.append(Gtk.ScrolledWindow(child=l, vscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_width=True, max_content_width=640))
                self.append(w); self.czesci.append((n[0], w, l, u))
        for k, (n, c) in enumerate(zip(nowe, self.czesci)):
            if n[0] == 't' and self.kto == 'ai': c[2].ustaw(n[1], pisze and k == len(nowe) - 1)
            else: c[2].set_text(n[1])

class Tekst(Gtk.Box):
    """Tekst odpowiedzi. Gotowe akapity i ten, ktory wlasnie powstaje, to osobne etykiety: przy dlugiej odpowiedzi przelicza sie tylko ostatni akapit."""
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL); self.a, self.b = (Gtk.Label(wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, xalign=0, selectable=True, max_width_chars=68, natural_wrap_mode=Gtk.NaturalWrapMode.WORD, visible=False) for _i in 'ab'); [(x.set_focusable(False), self.append(x)) for x in (self.a, self.b)]; self.ta = self.tb = None
    @staticmethod
    def wstaw(l, t, ogon=''):
        m = ozdob(t) + ogon
        try: Pango.parse_markup(m, -1, '\0'); l.set_markup(m)
        except GLib.Error: l.set_text(t)   # niedomkniete znaczniki w trakcie pisania
    def ustaw(self, t, pisze=False):
        i = t.rfind('\n') if pisze else -1; pusta = i > 0 and t[i - 1] == '\n'; a, b = (t[:i].rstrip('\n'), t[i + 1:]) if i > 0 else ('', t); ogon = ''
        if pisze:   # ostatnie slowa wylaniaja sie stopniowo, zamiast wskakiwac calymi kawalkami
            m = re.search(r'(\S+\s*)(\S+\s*)(\S*)$', b)
            for zn in ('**', '`'):   # pogrubienie widac od razu, bez gwiazdek w trakcie pisania
                if b.count(zn) % 2: b = b.removesuffix(zn) if b.endswith(zn) else b + zn; m = None
            if m and len(m[0]) < 60 and not re.search(r'[*`_#<>&\[\]]', m[0]): b = b[:m.start()]; ogon = ''.join(f"<span alpha='{p}%'>{GLib.markup_escape_text(x)}</span>" for p, x in zip((82, 58, 30), m.groups()) if x)
        if a != self.ta: self.ta = a; self.a.set_visible(bool(a)); a and self.wstaw(self.a, a)
        if (b, ogon) != self.tb: self.tb = (b, ogon); self.b.set_visible(bool(b or ogon)); self.wstaw(self.b, b, ogon)
        self.b.set_margin_top(21 if a and pusta else 0)

class Kropki(Gtk.DrawingArea):
    """Trzy falujace kropki, zanim przyjdzie pierwsze slowo. Bez karty graficznej 6 klatek na sekunde, zeby nie zabierac procesora modelowi."""
    def __init__(self):
        super().__init__(content_width=44, content_height=20, valign=Gtk.Align.CENTER); self.t0 = time.monotonic(); self.set_draw_func(self.rysuj); GLib.timeout_add(160 if LEKKO else 33, self.krok)
    def krok(self):
        if self.get_root() is None: return False
        self.queue_draw(); return True
    def rysuj(self, _a, c, w, h):
        k = self.get_color(); f = (time.monotonic() - self.t0) * 5
        for i in range(3): s = max(0, math.sin(f - i * .9)); c.set_source_rgba(k.red, k.green, k.blue, .3 + .6 * s); c.arc(7 + i * 14, h / 2 + 2 - 4 * s, 4, 0, 6.2832); c.fill()

class Okno(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='MistAI', width_request=380, height_request=460); styl.rozmiar_okna(self, 1020, 740); self.add_css_class('mist'); self.add_css_class('ai'); self.silnik = silnik_ai.Silnik(); self.budzenie = None; self.rozm = None; self.pisze = False; self.czas = 0; self.motyw = None; self.system = silnik_ai.instrukcja(wersja())
        # pasek boczny: rozmowy
        self.lista = Gtk.ListBox(); self.lista.add_css_class('navigation-sidebar'); self.lista.connect('row-activated', lambda _x, r: self.otworz(r.dane)); nowa = Gtk.Button(margin_start=12, margin_end=12, margin_top=4, margin_bottom=8); b = Gtk.Box(spacing=9, halign=Gtk.Align.CENTER); b.append(Gtk.Image(icon_name='document-new-symbolic')); b.append(Gtk.Label(label=_('Nowa rozmowa'))); nowa.set_child(b); nowa.add_css_class('pill'); nowa.connect('clicked', lambda _x: self.nowa())
        dol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_start=8, margin_end=8, margin_bottom=10, margin_top=4)
        for t, i, f in ((_('Modele'), 'mistos-ai-symbolic', self.okno_modeli), (_('Wygląd'), 'preferences-desktop-appearance-symbolic', self.okno_wygladu), (_('Usuń wszystkie rozmowy'), 'user-trash-symbolic', self.usun_wszystkie)):
            g = Gtk.Button(); b = Gtk.Box(spacing=11); b.append(Gtk.Image(icon_name=i)); b.append(Gtk.Label(label=t, xalign=0)); g.set_child(b); g.add_css_class('flat'); g.connect('clicked', lambda _x, f=f: f()); dol.append(g)
        bok = Adw.ToolbarView(content=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=self.lista)); bok.add_top_bar(Adw.HeaderBar(title_widget=Gtk.Label(label='MistAI', css_classes=['heading']))); bok.add_top_bar(nowa); self.szukaj = Gtk.SearchEntry(placeholder_text=_('Szukaj w rozmowach'), margin_start=12, margin_end=12, margin_bottom=8); self.szukaj.connect('search-changed', lambda _e: self.filtruj()); self.szukaj.connect('activate', lambda _e: (r := self.lista.get_row_at_index(0)) and self.otworz(r.dane)); bok.add_top_bar(self.szukaj); bok.add_bottom_bar(dol)
        # rozmowa
        self.wyb = Gtk.MenuButton(always_show_arrow=True); self.wyb.add_css_class('flat'); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER); self.nazwa = Gtk.Label(); self.nazwa.add_css_class('heading'); self.stan = Gtk.Label(); self.stan.add_css_class('stan'); self.stan.add_css_class('akcent'); v.append(self.nazwa); v.append(self.stan); self.wyb.set_child(v)
        gora = Adw.HeaderBar(title_widget=self.wyb)
        self.srodek = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=13, margin_top=16, margin_bottom=16, margin_start=20, margin_end=20, vexpand=True, valign=Gtk.Align.END); self.prz = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=Adw.Clamp(child=self.srodek, maximum_size=780)); a = self.prz.get_vadjustment(); self.nadole = True
        self.ost_v = 0
        def przewinieto(a):   # rozmowa trzyma sie dolu, dopoki uzytkownik sam nie przewinie w gore
            v = a.get_value()
            if v + a.get_page_size() > a.get_upper() - 60: self.nadole = True
            elif v < self.ost_v - 2: self.nadole = False
            self.ost_v = v
        a.connect('value-changed', przewinieto); a.connect('changed', lambda a: self.nadole and a.set_value(a.get_upper()))
        self.pole = Gtk.Entry(hexpand=True, placeholder_text=_('Zapytaj o cokolwiek…')); self.pole.add_css_class('pytanie'); self.pole.connect('activate', lambda _x: self.wyslij(self.pole.get_text())); self.wys = Gtk.Button(icon_name='mail-send-symbolic', tooltip_text=_('Wyślij'), valign=Gtk.Align.CENTER, width_request=48, height_request=48); self.wys.add_css_class('circular'); self.wys.add_css_class('wyslij'); self.wys.connect('clicked', lambda _x: self.zakoncz() if self.pisze else self.wyslij(self.pole.get_text()))
        self.zal = []; self.zal_box = Adw.WrapBox(child_spacing=7, line_spacing=7, margin_start=22, margin_end=22, margin_top=6, visible=False); self.plus = Gtk.MenuButton(icon_name='list-add-symbolic', tooltip_text=_('Dodaj plik, zdjęcie albo film'), valign=Gtk.Align.CENTER, css_classes=['plus'], popover=self.menu_plus())
        d = Gtk.Box(spacing=10, margin_start=20, margin_end=20, margin_top=6, margin_bottom=4); d.append(self.plus); d.append(self.pole); d.append(self.wys); self.wejscie = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.wejscie.append(Adw.Clamp(child=self.zal_box, maximum_size=780)); self.wejscie.append(Adw.Clamp(child=d, maximum_size=780)); self.wejscie.append(tekst(_('MistAI może się mylić. Ważne rzeczy sprawdzaj.'), 'dim-label', 'caption', margin_bottom=10))
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(self.prz); v.append(self.wejscie); self.stos = Gtk.Stack(); self.stos.add_named(v, 'rozmowa'); self.stos.add_named(Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=self.powitanie_modeli()), 'brak')
        self.dymki = Adw.ToastOverlay(child=self.stos); tr = Adw.ToolbarView(content=self.dymki); tr.add_top_bar(gora); self.podzial = Adw.NavigationSplitView(sidebar=Adw.NavigationPage(title='MistAI', child=bok), content=Adw.NavigationPage(title='MistAI', child=tr), min_sidebar_width=220, max_sidebar_width=280); self.podzial.set_show_content(True); self.set_content(self.podzial)
        p = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 720sp')); p.add_setter(self.podzial, 'collapsed', True); self.add_breakpoint(p)
        self.waskie = False; q = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 500sp')); q.add_setter(self.podzial, 'collapsed', True)
        def szer(w): self.waskie = w; f = getattr(self, 'siatka_z', None); f is not None and (f.set_min_children_per_line(1 if w else 2), f.set_max_children_per_line(1 if w else 2))
        q.connect('apply', lambda _q: szer(True)); q.connect('unapply', lambda _q: szer(False)); self.add_breakpoint(q)
        cel = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY); cel.connect('drop', lambda _c, l, _x, _y: self.dodaj_pliki([f.get_path() for f in l.get_files() if f.get_path()]) or True); self.add_controller(cel); wkl = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); wkl.connect('key-pressed', self.wklejanie); self.pole.add_controller(wkl)
        self.ustaw_motyw(wczytaj().get('motyw', 'system')); self.odswiez_liste(); self.nowa(); self.odswiez_model(); self.connect('close-request', self.zamykanie); self.obudz()

    def fokus(self):
        """Kursor do pola, ale bez zaznaczania tego, co uzytkownik juz w nim napisal."""
        if self.get_focus() is not None and self.get_focus().is_ancestor(self.pole): return
        self.pole.grab_focus_without_selecting(); self.pole.set_position(-1)
    # ------------------------------------------------ zalaczniki
    def menu_plus(self):
        p = Gtk.Popover(); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, width_request=270)
        def poz(t, o, ik, f): b = Gtk.Button(css_classes=['flat']); r = Gtk.Box(spacing=12); r.append(kafelek(*ik)); w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); w.append(Gtk.Label(label=t, xalign=0, css_classes=['heading'])); w.append(Gtk.Label(label=o, xalign=0, css_classes=['caption', 'dim-label'])); r.append(w); b.set_child(r); b.connect('clicked', lambda _x: (p.popdown(), f())); v.append(b)
        poz(_('Plik'), _('Tekst, PDF, Word, Excel, kod'), ('text-x-generic-symbolic', 'niebieski'), lambda: self.wybierz_pliki(None)); poz(_('Zdjęcie'), _('Zapytaj, co na nim jest'), ('image-x-generic-symbolic', 'roz'), lambda: self.wybierz_pliki('image')); poz(_('Film'), _('Obejrzę kilka klatek'), ('video-x-generic-symbolic', 'fiolet'), lambda: self.wybierz_pliki('video'))
        if O.mozna(): poz(_('Stwórz obraz'), _('Opisz, co narysować'), ('applications-graphics-symbolic', 'pomarancz'), self.tryb_obrazu)
        p.set_child(v); return p
    def tryb_obrazu(self): self.pole.set_text(_('Narysuj ')); self.fokus(); self.pole.set_position(-1)
    def wybierz_pliki(self, rodz):
        d = Wybor(title=_('Dodaj do rozmowy'))
        if rodz: f = Gtk.FileFilter(name=_('Zdjęcia') if rodz == 'image' else _('Filmy')); f.add_mime_type(rodz + '/*'); d.set_default_filter(f)
        def koniec(d, r):
            try: self.dodaj_pliki([f.get_path() for f in d.open_multiple_finish(r) if f.get_path()])
            except GLib.Error: pass   # anulowano
        d.open_multiple(self, None, koniec)
    def dodaj_pliki(self, pliki):
        for p in pliki[:max(0, 5 - len(self.zal))]:
            x = {'p': p, 'dane': None}; r = Gtk.Box(spacing=8, css_classes=['zal']); x['w'] = r; ik = Gtk.Image(gicon=Gio.content_type_get_icon(Gio.content_type_guess(p, None)[0]), pixel_size=24); n = Gtk.Label(label=os.path.basename(p), ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=22); kr = Adw.Spinner(width_request=18, height_request=18); u = Gtk.Button(icon_name='window-close-symbolic', tooltip_text=_('Usuń'), css_classes=['flat', 'circular']); u.connect('clicked', lambda _x, x=x: self.usun_zal(x)); [r.append(w) for w in (ik, n, kr, u)]; self.zal.append(x); self.zal_box.append(r); self.zal_box.set_visible(True)
            def praca(p=p, x=x, ik=ik, kr=kr):
                try: d, e = Z.wczytaj(p, max(3000, int(self.silnik.znakow() * .7))), None
                except (Z.Blad, OSError, ValueError, subprocess.SubprocessError) as b: d, e = None, str(b)
                def po():
                    kr.set_visible(False)
                    if e: self.usun_zal(x); self.dymki.add_toast(Adw.Toast(title=os.path.basename(p) + ': ' + e, timeout=6)); return
                    x['dane'] = d; d.get('obrazy') and ik.set_from_file(d['obrazy'][0])
                    if d.get('obrazy') and x in self.zal: self.potrzebny_wzrok()
                na_okno(lambda: po() and False)
            x['watek'] = threading.Thread(target=praca, daemon=True); x['watek'].start()
        self.fokus()
    def usun_zal(self, x):
        if x in self.zal: self.zal.remove(x); self.zal_box.remove(x['w']); self.zal_box.set_visible(bool(self.zal))
    def wklejanie(self, _k, kv, _kod, m):
        c = self.get_clipboard()
        if kv not in (Gdk.KEY_v, Gdk.KEY_V) or not m & Gdk.ModifierType.CONTROL_MASK or not c.get_formats().contain_gtype(Gdk.Texture): return False
        def koniec(c, r):
            try: t = c.read_texture_finish(r)
            except GLib.Error: return
            if t: os.makedirs(Z.KAT, mode=0o700, exist_ok=True); p = os.path.join(Z.KAT, _('wklejony obraz') + '.png'); t.save_to_png(p); self.dodaj_pliki([p])
        c.read_texture_async(None, koniec); return True
    def potrzebny_wzrok(self):
        """Zdjecia rozumie tylko czesc modeli, i to po pobraniu dodatku. Pytamy raz, zanim uzytkownik wysle pytanie."""
        m = silnik_ai.model()
        if not m or m.widzi or getattr(self, 'pyta_wzrok', False): return
        self.pyta_wzrok = True; inny = next((x for x in silnik_ai.MODELE if x.widzi), None); cel = m if m.oczy else inny or next(x for x in silnik_ai.MODELE if x.ident == 'Qwen3.5-2B'); gb = lambda x: f'{x:.1f} GB'.replace('.', ',')
        d = Adw.AlertDialog(heading=_('Żeby zobaczyć zdjęcie, potrzebuję dodatku'), body=_('{} umie rozumieć zdjęcia po pobraniu dodatku ({}).').format(m.nazwa, gb(m.oczy_gb)) if m.oczy else _('{} rozumie tylko tekst. Model {} widzi zdjęcia i już go masz.').format(m.nazwa, cel.nazwa) if inny else _('{} rozumie tylko tekst. Pobrać model {} ({}), który widzi zdjęcia?').format(m.nazwa, cel.nazwa, gb(cel.gb + cel.oczy_gb))); d.add_response('nie', _('Nie teraz')); d.add_response('tak', _('Przełącz') if inny and not m.oczy else _('Pobierz')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_default_response('tak')
        def odp(_d, r):
            self.pyta_wzrok = False
            if r != 'tak': return
            if cel.widzi: self.zmien_model(cel); return
            kroki = ([] if cel.jest else [(lambda po, st: silnik_ai.pobierz(po, cel, st), cel.gb)]) + [(lambda po, st: silnik_ai.pobierz_oczy(po, cel, st), cel.oczy_gb)]; self.pobieranie(_('Pobieram dodatek do zdjęć'), kroki, lambda: self.zmien_model(cel) if cel is not silnik_ai.model() else self.odswiez_model())
        d.connect('response', odp); d.present(self)
    def pobieranie(self, tytul, kroki, po):
        """Okienko z postepem; zamkniecie go nie przerywa pobierania, przerywa je przycisk."""
        d = Adw.AlertDialog(heading=tytul, body='0%'); p = Gtk.ProgressBar(); d.set_extra_child(p); d.add_response('ukryj', _('Ukryj')); d.add_response('stop', _('Przerwij')); d.set_response_appearance('stop', Adw.ResponseAppearance.DESTRUCTIVE); stan = [False]; pobierane['dodatek'] = stan; d.connect('response', lambda _d, r: r == 'stop' and stan.__setitem__(0, True)); d.present(self); cale = sum(g for _f, g in kroki)
        def praca():
            e, ok, za = None, True, 0
            for f, g in kroki:
                def postep(x, za=za, g=g): u = (za + x * g) / cale; na_okno(lambda: (p.set_fraction(u), d.set_body(f'{int(u * 100)}%')) and False)
                try: ok = f(postep, lambda: stan[0])
                except Exception as x: e, ok = str(x), None   # siec, miejsce, suma kontrolna
                if not ok: break
                za += g
            def koniec():
                pobierane.pop('dodatek', None); d.force_close()
                if e: blad(self, _('Nie udało się pobrać'), e)
                elif ok: self.dymki.add_toast(Adw.Toast(title=_('Gotowe'))); po()
            na_okno(lambda: koniec() and False)
        threading.Thread(target=praca, daemon=True).start()

    # ------------------------------------------------ budzenie i usypianie modelu
    def obudz(self, wzrok=False):
        """Model wstaje od razu po otwarciu okna, zanim uzytkownik napisze pytanie. Ze wzrokiem dopiero, gdy w rozmowie jest zdjecie."""
        if wzrok and self.silnik.dziala() and not self.silnik.wzrok and not (self.budzenie and self.budzenie.is_alive()): self.silnik.stop(); self.silnik = silnik_ai.Silnik(); self.budzenie = None
        if self.czas: GLib.source_remove(self.czas); self.czas = 0
        if not silnik_ai.gotowy() or self.silnik.dziala() or (self.budzenie and self.budzenie.is_alive()): return
        self.blad_startu = None; self.pokaz_stan(_('Budzę model…'), True); s = self.silnik
        def praca():
            t = time.monotonic()
            try: s.start(self.system, wzrok)
            except Exception as e: self.blad_startu = str(e)   # brak pamieci albo uszkodzony plik: powod trafia do rozmowy
            na_okno(lambda: self.pokaz_stan('● ' + _('Gotowy') if not self.blad_startu else _('Nie udało się uruchomić')) and False); print(f'MistAI: model gotowy po {time.monotonic() - t:.1f} s', file=sys.stderr)
        self.budzenie = threading.Thread(target=praca, daemon=True); self.budzenie.start()
    def pokaz_stan(self, t, budzi=False): self.stan.set_label(t); (self.stan.add_css_class if budzi else self.stan.remove_css_class)('budzi')
    def zamykanie(self, _x):
        self.zakoncz(); self.set_visible(False)
        def koniec():
            if pobierane: return True   # pobieranie modelu trwa dalej takze po zamknieciu okna
            self.czas = 0; self.silnik.stop(); self.get_application().quit(); return False
        self.czas = GLib.timeout_add_seconds(POGOTOWIE if self.silnik.dziala() else 1, koniec); return True
    def zmien_model(self, m):
        self.zakoncz(); silnik_ai.wybierz(m); self.silnik.stop(); self.silnik = silnik_ai.Silnik(); self.budzenie = None; self.odswiez_model(); self.obudz()
    def odswiez_model(self):
        m = silnik_ai.model(); self.stos.set_visible_child_name('rozmowa' if m else 'brak'); self.nazwa.set_label(m.nazwa if m else 'MistAI'); self.stan.set_visible(bool(m)); self.wyb.set_sensitive(bool(m)); pop = Gtk.Popover(); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, width_request=300)
        for x in silnik_ai.MODELE:
            if not x.jest: continue
            g = Gtk.Button(); b = Gtk.Box(spacing=10); t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True); t.append(Gtk.Label(label=x.nazwa, xalign=0, css_classes=['heading'])); t.append(Gtk.Label(label=_(x.opis), xalign=0, css_classes=['caption', 'dim-label'])); b.append(t); b.append(Gtk.Image(icon_name='object-select-symbolic', visible=x is m)); g.set_child(b); g.add_css_class('flat'); g.connect('clicked', lambda _x, x=x: (pop.popdown(), x is silnik_ai.model() or self.zmien_model(x))); v.append(g)
        v.append(Gtk.Separator()); g = Gtk.Button(label=_('Więcej modeli…')); g.add_css_class('flat'); g.connect('clicked', lambda _x: (pop.popdown(), self.okno_modeli())); v.append(g); pop.set_child(v); self.wyb.set_popover(pop)

    # ------------------------------------------------ rozmowy zapisane na dysku
    wszystkie = None
    def odswiez_liste(self):
        if self.wszystkie is None:   # z dysku tylko raz; potem rozmowy sa w pamieci, wiec wyslanie pytania nie czyta setek plikow
            self.wszystkie = {}
            for f in [x for x in os.listdir(ROZMOWY) if x.endswith('.json')] if os.path.isdir(ROZMOWY) else []:
                try: d = json.load(open(os.path.join(ROZMOWY, f), encoding='utf-8')); d['plik'] = f; self.wszystkie[f] = d
                except (OSError, ValueError): pass
        self.filtruj()
    @staticmethod
    def pasuje(d, q):
        """Slowa w dowolnej kolejnosci, w tytule albo w tresci; zwraca urywek z trafieniem albo pusty napis, gdy wystarczy tytul."""
        tyt = (d.get('tytul') or '').casefold(); calosc = ' '.join(m['content'] for m in d['wiad'] if isinstance(m.get('content'), str)); c = calosc.casefold()
        if not all(s in tyt or s in c for s in q): return None
        if all(s in tyt for s in q): return ''
        k = max(0, c.find(next(s for s in q if s not in tyt)) - 24); return ('…' if k else '') + re.sub(r'\s+', ' ', calosc[k:k + 90])
    def filtruj(self):
        q = self.szukaj.get_text().casefold().split(); w = []
        for d in sorted(self.wszystkie.values(), key=lambda d: -d.get('czas', 0)):
            u = self.pasuje(d, q) if q else ''
            if u is not None: w.append((d, u))
            if len(w) >= 200: break
        pod = [(d['plik'], d.get('tytul'), u) for d, u in w]
        if pod != getattr(self, 'na_liscie', None):
            self.na_liscie = pod
            while (r := self.lista.get_row_at_index(0)): self.lista.remove(r)
            for d, ur in w:
                b = Gtk.Box(spacing=6); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER); v.append(Gtk.Label(label=d.get('tytul') or '…', xalign=0, ellipsize=Pango.EllipsizeMode.END)); ur and v.append(Gtk.Label(label=ur, xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=['dim-label', 'urywek'])); b.append(v); u = Gtk.Button(icon_name='user-trash-symbolic', tooltip_text=_('Usuń')); u.add_css_class('flat'); u.connect('clicked', lambda _x, d=d: self.usun_rozmowe(d)); m = Gtk.Box(css_classes=['male']); m.append(u); b.append(m); r = Gtk.ListBoxRow(child=b, css_classes=['rozmowa']); r.dane = d; self.lista.append(r)
            if q and not w: r = Gtk.ListBoxRow(child=Gtk.Label(label=_('Nic nie znaleziono'), css_classes=['dim-label'], margin_top=10, margin_bottom=10), activatable=False, selectable=False); self.lista.append(r)
        k = 0
        while (r := self.lista.get_row_at_index(k)):
            if self.rozm and getattr(r, 'dane', {}).get('plik') and self.rozm.get('plik') == r.dane['plik']: self.lista.select_row(r); break
            k += 1
    def zapisz_rozmowe(self, d=None):
        d = d or self.rozm; d.setdefault('plik', f'{int(time.time() * 1000)}.json'); d['czas'] = time.time(); d['tytul'] = re.sub(r'\s+', ' ', d['wiad'][0]['content'])[:60]
        if U.czytaj(U.PULPIT, 'ai-historia') is False: return   # rozmowa zyje tylko do zamkniecia okna
        os.makedirs(ROZMOWY, mode=0o700, exist_ok=True); p = os.path.join(ROZMOWY, d['plik'])
        with open(p + '.nowy', 'w', encoding='utf-8') as f: json.dump({k: v for k, v in d.items() if k != 'plik'}, f, ensure_ascii=False)
        os.replace(p + '.nowy', p)   # zamkniecie w trakcie zapisu nie uszkodzi rozmowy
        self.wszystkie[d['plik']] = d; self.odswiez_liste()
    def usun_rozmowe(self, d):
        obecna = self.rozm and self.rozm.get('plik') == d['plik']; obecna and self.zakoncz()
        try: os.remove(os.path.join(ROZMOWY, d['plik']))
        except OSError: pass
        self.wszystkie.pop(d['plik'], None)
        if obecna: self.nowa()
        self.odswiez_liste()
    def usun_wszystkie(self):
        d = Adw.AlertDialog(heading=_('Usunąć wszystkie rozmowy?'), body=_('Tego nie da się cofnąć. Modele zostaną.')); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Usuń')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE)
        def odp(_d, r):
            if r != 'tak': return
            self.zakoncz()
            for f in os.listdir(ROZMOWY) if os.path.isdir(ROZMOWY) else []: os.remove(os.path.join(ROZMOWY, f))
            self.wszystkie = {}; self.nowa(); self.odswiez_liste()
        d.connect('response', odp); d.present(self)
    def wyczysc(self):
        while (c := self.srodek.get_first_child()): self.srodek.remove(c)
        self.zach = self.chipy = None; self.nadole = True
    def nowa(self):
        self.zakoncz(); self.rozm = {'wiad': []}; self.lista.unselect_all(); self.wyczysc(); self.podzial.set_show_content(True); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_bottom=16); i = Gtk.Image(icon_name='mistos-ai', pixel_size=76); i.add_css_class('logo'); v.append(i); v.append(tekst(_('W czym pomóc?'), 'powitanie'))
        f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=2, min_children_per_line=1 if self.waskie else 2, homogeneous=True, row_spacing=10, column_spacing=10); self.siatka_z = f   # dwie rowne kolumny takze wtedy, gdy trafi sie dlugie pytanie
        for ik, kol, t, p, _pora in zachety(): b = Gtk.Box(spacing=13); b.append(kafelek(ik, kol)); b.append(Gtk.Label(label=_(t), xalign=0, wrap=True, hexpand=True, max_width_chars=18)); g = Gtk.Button(child=b); g.add_css_class('zacheta'); g.connect('clicked', lambda _x, p=p or t: self.wyslij(_(p))); f.append(Gtk.FlowBoxChild(child=g, focusable=False))
        v.append(f); los = Gtk.Button(label=_('Inne pytania'), halign=Gtk.Align.CENTER); los.add_css_class('chip'); los.connect('clicked', lambda _x: self.nowa()); v.append(los); self.srodek.append(v); self.zach = v; self.fokus()
    def otworz(self, d):
        if self.pisze and self.rozm.get('plik') == d.get('plik'): return
        self.zakoncz(); self.rozm = d; self.wyczysc(); self.podzial.set_show_content(True)
        for m in d['wiad']:
            w = Dymek('ja' if m['role'] == 'user' else 'ai'); w.zalaczniki(m.get('zal'))
            if m['content'] or not (m.get('zal') or m.get('obrazy')): w.ustaw(silnik_ai.bez_znacznikow(m['content']) if m['role'] != 'user' else m['content'])
            for o in m.get('obrazy') or []:
                if os.path.exists(o): w.obraz(o, m.get('opis', ''))
            w.koniec(); self.srodek.append(w)
        if d['wiad'] and d['wiad'][-1]['role'] == 'assistant': self.po_odpowiedzi(d['wiad'][-1]['content'], pytania=False)
        self.fokus()

    # ------------------------------------------------ pytanie i odpowiedz
    def wyslij(self, t):
        t = t.strip()
        if any(x['dane'] is None for x in self.zal):   # plik jeszcze sie czyta: wysylamy zaraz po nim
            GLib.timeout_add(200, lambda: self.wyslij(t) and False); return
        if not t and self.zal: t = _('Co jest na tym zdjęciu?') if self.zal[0]['dane']['rodzaj'] == 'obraz' else _('Co dzieje się w tym filmie?') if self.zal[0]['dane']['rodzaj'] == 'film' else _('O czym jest ten plik?')
        if not t or not silnik_ai.gotowy(): return
        self.zakoncz(); profil.dodaj('ai'); self.fokus()   # zanim zniknie klikniety przycisk: inaczej fokus przeskakuje na tekst w dymku i zaznacza go caly
        if self.zach: self.srodek.remove(self.zach); self.zach = None
        zal = [x['dane'] for x in self.zal]; [self.usun_zal(x) for x in list(self.zal)]; m = {'role': 'user', 'content': t, **({'zal': zal} if zal else {})}
        if Z.chce_plik(t) and not O.chce(t): m['dopisek'] = Z.DOPISEK
        self.pole.set_text(''); d = Dymek('ja'); d.zalaczniki(zal); d.ustaw(t); self.srodek.append(d); self.rozm['wiad'].append(m); self.zapisz_rozmowe(); self.rysuj(t) if not zal and O.mozna() and O.chce(t) else self.odpowiedz()
    def odpowiedz(self, wsk=None):
        """wsk: jednorazowa wskazowka (dluzej, krocej...), ktorej nie ma w zapisanej rozmowie."""
        if self.chipy: self.srodek.remove(self.chipy); self.chipy = None
        wzrok = bool(silnik_ai.model() and silnik_ai.model().widzi) and any(x.get('obrazy') for m in self.rozm['wiad'][-6:] for x in m.get('zal') or [])
        self.silnik.przerwij_krotkie(); self.nadole = True; self.obudz(wzrok); d = Dymek('ai'); d.czeka(_('Oglądam…') if wzrok else '' if self.silnik.dziala() and not (self.budzenie and self.budzenie.is_alive()) else _('Budzę model…')); self.srodek.append(d); self.pisze = True; self.wys.set_icon_name('media-playback-stop-symbolic'); s = self.silnik; surowe = [dict(m) for m in self.rozm['wiad']]; stan = self.odp = {'t': '', 'pok': 0, 'gotowe': None, 'koniec': False, 'dymek': d, 'rozm': self.rozm}; pocz = time.monotonic(); ost = [pocz]
        if wsk and surowe: surowe[-1]['dopisek'] = '\n'.join(x for x in (surowe[-1].get('dopisek'), wsk) if x)
        def rysuj():
            """Model oddaje tekst nierowno, po kilka liter. Na ekran trafia rownym tempem: zaleglosc znika w ok. 0,4 s, wiec nic sie nie spoznia ani nie skacze."""
            if stan['koniec']: return False
            n = time.monotonic(); dt, ost[0] = n - ost[0], n; t = stan['t']
            if not t:
                if n - pocz > 3 and self.silnik.dziala() and not (self.budzenie and self.budzenie.is_alive()): d.czeka(_('Czytam pytanie…') if n - pocz < 12 else _('Jeszcze chwila, komputer liczy…'))
            else:
                zal = len(t) - stan['pok']
                if zal > 0: stan['pok'] = min(len(t), stan['pok'] + max(1, math.ceil(zal * min(1, dt / (.16 if stan['gotowe'] else .42))))); d.ustaw(re.sub(r'```[^\n`]*$', '', silnik_ai.bez_znacznikow(t[:stan['pok']])), True)   # nazwa jezyka kodu dopiero cala
            if stan['gotowe'] and stan['pok'] >= len(t): self.domknij(stan, stan['gotowe'][0]); return False
            return True
        GLib.timeout_add(75 if LEKKO else 28, rysuj)
        def praca():
            err = None
            try:
                if self.budzenie: self.budzenie.join()
                if stan['koniec']: return   # w miedzyczasie zamknieto okno albo zaczeto nowa rozmowe
                if self.blad_startu: raise RuntimeError(self.blad_startu)
                wiad = [{'role': 'system', 'content': self.system}] + [Z.dla_modelu(m, s.wzrok) for m in surowe]
                for k in s.rozmowa(wiad):
                    if stan['koniec']: return
                    stan['t'] += k
            except Exception as e: err = str(e)   # brak pamieci, silnik nie wstal, przerwane polaczenie: komunikat w dymku
            stan['gotowe'] = (err,)
        threading.Thread(target=praca, daemon=True).start()
    odp = None; byly_pytania = []
    def zakoncz(self):
        """Uzytkownik zamknal okno, przerwal albo zaczal cos innego: to, co juz napisane, zostaje w rozmowie, a model od razu przestaje liczyc."""
        if self.pisze and self.odp: self.odp.get('rysunek') and self.odp['rysunek'].przerwij(); self.silnik.przerwij(); self.domknij(self.odp)
    def domknij(self, stan, err=None):
        """Zapisuje odpowiedz w tej rozmowie, w ktorej powstala. Druga proba (watek konczy sie pozniej niz okno) nic juz nie robi."""
        if stan['koniec']: return False
        stan['koniec'] = True; self.pisze = False; self.wys.set_icon_name('mail-send-symbolic'); d, c, r = stan['dymek'], stan['t'], stan['rozm']; d.remove_css_class('mysli')
        if c: d.ustaw(silnik_ai.bez_znacznikow(c) or '…'); d.koniec(); r['wiad'].append({'role': 'assistant', 'content': c}); self.zapisz_rozmowe(r); self.wolny_model()
        else: d.ustaw((_('Nie udało się uruchomić asystenta.') + ' ' + err) if err else _('Przerwano.'))
        if r is self.rozm: self.po_odpowiedzi(c, pytania=bool(c) and not err and self.get_visible()); self.fokus()
        return False
    def na_dol(self):
        """Po dolozeniu czegos pod odpowiedzia: przewin, jesli uzytkownik byl na dole rozmowy."""
        if not self.nadole: return
        a = self.prz.get_vadjustment(); [GLib.timeout_add(ms, lambda: a.set_value(a.get_upper()) and False) for ms in (30, 120)]
    def wolny_model(self):
        """Raz podpowiada szybszy model, gdy ten pisze wolniej, niz sie czyta."""
        v, m = self.silnik.szybkosc, silnik_ai.model(); u = wczytaj(); szybszy = next((x for x in silnik_ai.MODELE if x.ident == 'Qwen3.5-2B'), None)
        if not v or not m or v > 7 or u.get('wolny_' + m.ident) or not szybszy or m.gb <= szybszy.gb + .2: return
        zapisz(**{'wolny_' + m.ident: True}); x = Adw.Toast(title=_('{} jest wolny na tym komputerze. {} pisze około {} razy szybciej.').format(m.nazwa, szybszy.nazwa, round(m.gb / szybszy.gb)), button_label=_('Używaj') if szybszy.jest else _('Pobierz'), timeout=12)
        x.connect('button-clicked', lambda _x: self.zmien_model(szybszy) if szybszy.jest else self.pobieranie(_('Pobieram model') + ' ' + szybszy.nazwa, [(lambda po, st: silnik_ai.pobierz(po, szybszy, st), szybszy.gb)], lambda: self.zmien_model(szybszy))); self.dymki.add_toast(x)
    def jeszcze_raz(self, wsk=None):
        self.zakoncz(); stara = None
        if self.rozm['wiad'] and self.rozm['wiad'][-1]['role'] == 'assistant': stara = self.rozm['wiad'].pop()
        if not self.rozm['wiad']: return
        self.otworz(self.rozm)
        if stara and stara.get('obrazy'): self.rysuj(self.rozm['wiad'][-1]['content'], stara.get('opis')); return
        self.odpowiedz(wsk and ((f'{_("Twoja poprzednia odpowiedź")}: "{silnik_ai.bez_znacznikow(stara["content"])[:1500]}"\n\n' if stara else '') + _(wsk)))
    # ------------------------------------------------ obrazy
    def rysuj(self, t, opis=None):
        """Obraz z opisu: model jezykowy uklada krotki opis po angielsku, a osobny maly model rysuje."""
        if self.chipy: self.srodek.remove(self.chipy); self.chipy = None
        d = Dymek('ai'); self.srodek.append(d); self.nadole = True; r = self.rozm
        def zdanie(x): d.remove_css_class('mysli'); d.ustaw(x); r['wiad'].append({'role': 'assistant', 'content': x}); self.zapisz_rozmowe(r); r is self.rozm and self.po_odpowiedzi(x, pytania=False)
        if O.niedozwolone(t): zdanie(_('Takiego obrazu nie narysuję. Mogę za to stworzyć krajobraz, zwierzę, postać z bajki albo tapetę.')); return
        if not O.gotowy():
            zdanie(_('Do rysowania potrzebuję dodatku ({}). Pobiera się raz, potem działa bez internetu.').format(silnik_ai.RYSOWNIK.rozmiar())); b = Gtk.Button(label=_('Pobierz dodatek'), css_classes=['pill', 'suggested-action'], halign=Gtk.Align.START); self.chipy.prepend(b)
            def gotowe(): r['wiad'].pop(); self.otworz(r); self.rysuj(t)
            b.connect('clicked', lambda _x: self.pobieranie(_('Pobieram dodatek do obrazów'), [(lambda po, st: silnik_ai.pobierz(po, silnik_ai.RYSOWNIK, st), silnik_ai.RYSOWNIK.gb)], gotowe)); return
        d.ustaw(_('Rysuję…')); d.add_css_class('mysli'); self.pisze = True; self.wys.set_icon_name('media-playback-stop-symbolic'); ry = O.Rysunek(); stan = self.odp = {'t': '', 'koniec': False, 'dymek': d, 'rozm': r, 'rysunek': ry}; self.silnik.przerwij_krotkie(); s = self.silnik; opis or self.obudz()
        def praca():
            e = p = None; o = opis
            try:
                if not o:
                    self.budzenie and self.budzenie.join(); w = s.krotko([{'role': 'system', 'content': 'You write prompts for an image generator.'}, {'role': 'user', 'content': 'Turn this request into one short English image description (subject, place, style, light; at most 30 words, no text in the picture): ' + t}], 90, {'type': 'object', 'properties': {'prompt': {'type': 'string', 'minLength': 5, 'maxLength': 260}}, 'required': ['prompt']}) if s.dziala() else ''
                    try: o = json.loads(w)['prompt'].strip()
                    except (ValueError, KeyError): o = O.CHCE.sub('', t).strip() or t
                if O.niedozwolone(o): raise RuntimeError(_('Takiego obrazu nie narysuję.'))
                if silnik_ai._dostepna_gb() < 1.4: s.stop()   # na chwile oddajemy pamiec modelu jezykowego
                if not stan['koniec']: p = ry.rysuj(o)
            except (RuntimeError, OSError) as x: e = str(x)
            na_okno(lambda: po(p, o, e) and False)
        def po(p, o, e):
            if stan['koniec']: return
            stan['koniec'] = True; self.pisze = False; self.wys.set_icon_name('mail-send-symbolic')
            if not p: zdanie(e or _('Przerwano.')); return
            d.remove_css_class('mysli'); d.ustaw(_('Gotowe:')); d.obraz(p, o); r['wiad'].append({'role': 'assistant', 'content': _('Gotowe:'), 'obrazy': [p], 'opis': o}); self.zapisz_rozmowe(r); r is self.rozm and self.po_odpowiedzi('', pytania=False, obraz=True)
        threading.Thread(target=praca, daemon=True).start()
    # ------------------------------------------------ przyciski pod odpowiedzia
    def po_odpowiedzi(self, c, pytania=True, obraz=False):
        """Pod odpowiedzia: kopiowanie, ocena, inna wersja, zapis do pliku, przejscia do ustawien i pytania, ktore mozna zadac dalej."""
        from centrum_strony import STRONY
        v = self.chipy = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9); r = Gtk.Box(spacing=2, css_classes=['male']); czysty = silnik_ai.bez_znacznikow(c); ost = self.rozm['wiad'][-1] if self.rozm['wiad'] and self.rozm['wiad'][-1]['role'] == 'assistant' else None
        def ik(i, t, f): g = Gtk.Button(icon_name=i, tooltip_text=t); g.add_css_class('flat'); g.connect('clicked', lambda _x: f()); r.append(g); return g
        if c: ik('edit-copy-symbolic', _('Kopiuj'), lambda: (self.get_clipboard().set(czysty), self.dymki.add_toast(Adw.Toast(title=_('Skopiowano'), timeout=2))))
        if ost and (c or obraz):
            def pokaz(): (tak.add_css_class if ost.get('ocena') == 1 else tak.remove_css_class)('wybrane'); (nie.add_css_class if ost.get('ocena') == -1 else nie.remove_css_class)('wybrane')
            def ocen(o): ost['ocena'] = 0 if ost.get('ocena') == o else o; self.zapisz_rozmowe(); pokaz()
            tak = ik('mistos-lubie-symbolic', _('Lubię tę odpowiedź'), lambda: ocen(1)); nie = Gtk.MenuButton(icon_name='mistos-nielubie-symbolic', tooltip_text=_('Nie podoba mi się'), css_classes=['flat']); r.append(nie); p = Gtk.Popover(); w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); w.append(Gtk.Label(label=_('Co poprawić?'), xalign=0, css_classes=['heading'], margin_start=10, margin_bottom=4, margin_top=4))
            for t, wsk in ZLE if not obraz else ((_('Narysuj inaczej'), None),): b = Gtk.Button(child=Gtk.Label(label=_(t), xalign=0), css_classes=['flat']); b.connect('clicked', lambda _x, wsk=wsk: (p.popdown(), ocen(-1) if ost.get('ocena') != -1 else None, self.jeszcze_raz(wsk))); w.append(b)
            p.set_child(w); nie.set_popover(p); pokaz()
        ik('view-refresh-symbolic', _('Jeszcze raz'), self.jeszcze_raz)
        if c and ost:
            m = Gtk.MenuButton(child=Adw.ButtonContent(icon_name='view-more-horizontal-symbolic', label=_('Więcej')), tooltip_text=_('Inna wersja i zapis'), css_classes=['flat']); r.append(m); p = Gtk.Popover(); w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, width_request=220)
            def naglowek(t): w.append(Gtk.Label(label=t, xalign=0, css_classes=['caption-heading', 'dim-label'], margin_start=10, margin_top=7, margin_bottom=2))
            def poz(t, i, f): x = Gtk.Box(spacing=11); x.append(Gtk.Image(icon_name=i)); x.append(Gtk.Label(label=t, xalign=0)); b = Gtk.Button(child=x, css_classes=['flat']); b.connect('clicked', lambda _x: (p.popdown(), f())); w.append(b)
            naglowek(_('Napisz inaczej')); [poz(_(t), i, lambda wsk=wsk: self.jeszcze_raz(wsk)) for t, i, wsk in INACZEJ]; naglowek(_('Pobierz jako')); [poz(n, i, lambda e=e: self.pobierz_odpowiedz(czysty, e)) for n, i, e in ((_('Dokument Word'), 'x-office-document-symbolic', '.docx'), ('PDF', 'x-office-document-symbolic', '.pdf'), (_('Zwykły tekst'), 'text-x-generic-symbolic', '.txt'))]
            shutil.which('spd-say') and (naglowek(_('Inne')), poz(_('Przeczytaj na głos'), 'audio-speakers-symbolic', lambda: subprocess.Popen(['spd-say', '-l', 'pl' if PL else 'en', re.sub(r'```.*?(```|$)|[*#`_]', ' ', czysty, flags=re.S)[:4000]], start_new_session=True))); p.set_child(Gtk.ScrolledWindow(child=w, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=460)); m.set_popover(p)
        v.append(r); cele = [x for x in silnik_ai.cele(c) if x in STRONY][:3]
        if cele:
            b = Gtk.Box(spacing=8)
            for x in cele: p = Gtk.Button(label=_('Otwórz') + ': ' + _(STRONY[x])); p.add_css_class('pill'); p.add_css_class('suggested-action'); p.connect('clicked', lambda _x, k=x: subprocess.Popen(['mistos-ustawienia', k], start_new_session=True)); b.append(p)
            v.append(b)
        self.srodek.append(v); self.na_dol()
        # propozycje wymysla model; po krotkim "czesc" albo "dzieki" nie ma czego proponowac
        if not (c and pytania) or not wczytaj().get('pytania', True) or U.czytaj(U.PULPIT, 'ai-propozycje') is False or len(czysty) < 60: return
        s = self.silnik; wiad = [{'role': 'system', 'content': self.system}] + [Z.dla_modelu(m, s.wzrok) for m in self.rozm['wiad']]
        def praca():
            try: w = s.pytania(wiad, self.byly_pytania); self.byly_pytania = (self.byly_pytania + w)[-12:]
            except Exception: return   # uzytkownik juz pisze dalej: podpowiedzi nie sa potrzebne
            def pokaz():
                if self.chipy is not v or len(w) < 3: return
                f = Adw.WrapBox(child_spacing=8, line_spacing=8)
                for x in w: g = Gtk.Button(child=Gtk.Label(label=x, wrap=True, xalign=0)); g.add_css_class('chip'); g.connect('clicked', lambda _x, x=x: self.wyslij(x)); f.append(g)
                v.append(f); self.na_dol()
            na_okno(lambda: pokaz() and False)
        threading.Thread(target=praca, daemon=True).start()
    def pobierz_odpowiedz(self, t, e):
        n = re.sub(r'[^\w -]', '', next((x for x in re.sub(r'[#*`]', '', t).splitlines() if x.strip()), 'MistAI'))[:40].strip() or 'MistAI'; c = Z.wolna(pobrane(), n + e)
        def praca():
            try: Z.zapisz(t if e != '.txt' else re.sub(r'(?m)^#+\s*|\*\*', '', t), c); b = None
            except (OSError, Z.Blad, subprocess.SubprocessError) as x: b = str(x)
            def po():
                x = Adw.Toast(title=b or _('Zapisano w Pobranych') + ': ' + os.path.basename(c), timeout=5)
                if not b: x.set_button_label(_('Otwórz')); x.connect('button-clicked', lambda _x: Gtk.FileLauncher(file=Gio.File.new_for_path(c)).launch(self, None, None))
                self.dymki.add_toast(x)
            na_okno(lambda: po() and False)
        threading.Thread(target=praca, daemon=True).start()
    def pytaj(self, pytanie=None, tekst_=None):
        """Wywolanie z menu Start, bledu, sklepu albo skrotu Super+I."""
        if not silnik_ai.gotowy(): return
        if pytanie: self.nowa(); self.wyslij(pytanie); return
        if not tekst_ or not tekst_.strip(): self.fokus(); return
        self.nowa(); self.srodek.remove(self.zach); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_bottom=16); v.append(tekst(_('Zaznaczony tekst'), 'powitanie')); l = Dymek('ai'); l.ustaw(tekst_.strip()[:700] + ('…' if len(tekst_.strip()) > 700 else '')); v.append(l); f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=2, homogeneous=True, row_spacing=10, column_spacing=10)
        for ik, kol, n, p in (('dialog-question-symbolic', 'niebieski', 'Wyjaśnij prosto', 'Wyjaśnij prosto ten tekst:'), ('format-justify-left-symbolic', 'zielony', 'Streść', 'Streść w kilku zdaniach ten tekst:'), ('document-edit-symbolic', 'pomarancz', 'Popraw błędy', 'Popraw błędy w tym tekście i podaj tylko poprawioną wersję:'), ('preferences-desktop-locale-symbolic', 'fiolet', 'Przetłumacz na polski' if PL else 'Translate to English', 'Przetłumacz na polski ten tekst:' if PL else 'Translate this text to English:')):
            b = Gtk.Box(spacing=13); b.append(kafelek(ik, kol)); b.append(Gtk.Label(label=_(n), xalign=0)); g = Gtk.Button(child=b); g.add_css_class('zacheta'); g.connect('clicked', lambda _x, p=p: self.wyslij(_(p) + '\n\n' + tekst_.strip())); f.append(Gtk.FlowBoxChild(child=g, focusable=False))
        v.append(f); self.srodek.append(v); self.zach = v

    # ------------------------------------------------ wyglad
    def ustaw_motyw(self, n):
        n = n if n in MOTYWY else 'system'
        if self.motyw: self.remove_css_class('t-' + self.motyw)
        self.motyw = n; self.add_css_class('t-' + n); a = self.get_application(); a.mist_motyw = {None: 'system', True: 'ciemny', False: 'jasny'}[MOTYWY[n][1]]; a.mist_odswiez()
    def okno_wygladu(self):
        d = Adw.Dialog(title=_('Wygląd'), content_width=560, content_height=560); s = Adw.PreferencesPage(); g = Adw.PreferencesGroup(title=_('Motyw')); f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3, min_children_per_line=2, homogeneous=True, row_spacing=10, column_spacing=10); pierwszy = None
        for n, (opis, *_r) in MOTYWY.items():
            p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7, css_classes=['probka', 'p-' + n]); x = Gtk.Box(halign=Gtk.Align.END, width_request=52, margin_top=13, margin_end=11, css_classes=['probka-d', 'd-ja']); y = Gtk.Box(halign=Gtk.Align.START, width_request=70, margin_start=11, css_classes=['probka-d', 'd-ai']); p.append(x); p.append(y); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); v.append(p); v.append(tekst(_(opis), 'heading')); b = Gtk.ToggleButton(child=v); b.add_css_class('motyw-ai'); b.add_css_class('flat')
            if pierwszy: b.set_group(pierwszy)
            else: pierwszy = b
            b.set_active(n == self.motyw); b.connect('toggled', lambda b, n=n: b.get_active() and (U.przejscie(), self.ustaw_motyw(n), zapisz(motyw=n))); f.append(b)
        g.add(f); s.add(g); g = Adw.PreferencesGroup(title=_('Podpowiedzi')); w = Adw.SwitchRow(title=_('Proponuj kolejne pytania'), subtitle=_('MistAI wymyśla je po każdej odpowiedzi'), active=wczytaj().get('pytania', True)); w.connect('notify::active', lambda w, _p: zapisz(pytania=w.get_active())); g.add(w); s.add(g); w = Adw.ToolbarView(content=s); w.add_top_bar(Adw.HeaderBar()); d.set_child(w); d.present(self)

    # ------------------------------------------------ modele
    def powitanie_modeli(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=20, margin_bottom=30, margin_start=20, margin_end=20); i = Gtk.Image(icon_name='mistos-ai', pixel_size=96); i.add_css_class('logo'); v.append(i); v.append(tekst(_('Poznaj MistAI'), 'powitanie')); v.append(tekst(_('Asystent, który działa na Twoim komputerze. Rozmowy nie trafiają do internetu. Wybierz model, pobiera się raz.'))); self.lista_modeli(v); return Adw.Clamp(child=v, maximum_size=640)
    def okno_modeli(self):
        d = Adw.Dialog(title=_('Modele'), content_width=600, content_height=640); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=10, margin_bottom=24, margin_start=16, margin_end=16); v.append(tekst(_('Większy model odpowiada mądrzej, ale wolniej. Możesz mieć ich kilka i przełączać u góry okna.'), 'dim-label')); self.lista_modeli(v); w = Adw.ToolbarView(content=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=v)); w.add_top_bar(Adw.HeaderBar()); d.set_child(w); d.present(self)
    def lista_modeli(self, v):
        zal = silnik_ai.zalecany(); g = Adw.PreferencesGroup(title=_('Dodatki')); m = silnik_ai.model(); gb = lambda x: f'{x:.1f} GB'.replace('.', ',')
        def dodatek(t, o, ik, jest, pob, usun):
            r = Adw.ActionRow(title=t, subtitle=o); r.add_prefix(kafelek(*ik)); b = Gtk.Button(label=_('Usuń') if jest else _('Pobierz'), valign=Gtk.Align.CENTER, css_classes=[] if jest else ['suggested-action']); r.add_suffix(b); g.add(r); b.connect('clicked', lambda _x: ((usun(), b.set_sensitive(False), r.set_subtitle(_('Usunięto'))) if jest else (b.set_sensitive(False), pob())) and None)
        if m and m.oczy: dodatek(_('Rozumienie zdjęć i filmów'), f'{m.nazwa} · {gb(m.oczy_gb)}', ('image-x-generic-symbolic', 'roz'), m.widzi, lambda: self.pobieranie(_('Pobieram dodatek do zdjęć'), [(lambda po, st: silnik_ai.pobierz_oczy(po, m, st), m.oczy_gb)], self.odswiez_model), lambda: os.remove(m.sciezka_oczu))
        if m and O.mozna(): dodatek(_('Tworzenie obrazów'), _('Rysuje z opisu') + f' · {gb(silnik_ai.RYSOWNIK.gb)}', ('applications-graphics-symbolic', 'pomarancz'), O.gotowy(), lambda: self.pobieranie(_('Pobieram dodatek do obrazów'), [(lambda po, st: silnik_ai.pobierz(po, silnik_ai.RYSOWNIK, st), silnik_ai.RYSOWNIK.gb)], lambda: None), lambda: silnik_ai.usun(silnik_ai.RYSOWNIK))
        if m: v.append(g)
        g = Adw.PreferencesGroup(title=_('Modele') if m else ''); v.append(g)
        for m in silnik_ai.MODELE:
            r = Adw.ActionRow(title=m.nazwa, subtitle=f'{_(m.opis)}\n{m.rozmiar()} · ' + _('komputer z {} GB pamięci').format(-int(-m.ram // 1))); r.add_prefix(kafelek('mistos-ai-symbolic', 'czerwony' if m.polski else 'fiolet' if m is zal else 'szary'))
            if m is zal: r.add_suffix(Gtk.Label(label=_('Zalecany'), css_classes=['success', 'heading']))
            elif m.polski: r.add_suffix(Gtk.Label(label=_('polski'), css_classes=['heading']))
            b = Gtk.Button(valign=Gtk.Align.CENTER); u = Gtk.Button(icon_name='user-trash-symbolic', tooltip_text=_('Usuń'), valign=Gtk.Align.CENTER); u.add_css_class('flat'); r.add_suffix(u); r.add_suffix(b); g.add(r)
            def stan(m=m, b=b, u=u): t = pobierane.get(m.ident); u.set_visible(m.jest); b.set_label(f'{int(t[0] * 100)}%' if t else _('Używany') if m.jest and silnik_ai.model() is m else _('Używaj') if m.jest else _('Pobierz')); b.set_sensitive(bool(t) or m.jest or silnik_ai.pasuje(m)); b.set_tooltip_text(_('Kliknij, żeby przerwać') if t else None if m.jest or silnik_ai.pasuje(m) else _('Za mało pamięci w tym komputerze')); (b.remove_css_class if m.jest or t else b.add_css_class)('suggested-action')
            def klik(_x, m=m, stan=stan):
                if m.ident in pobierane: pobierane[m.ident][1] = True; return
                if m.jest: self.zmien_model(m); [f() for f in list(widoki)]; return
                pobierane[m.ident] = [0, False]; stan()
                def praca():
                    try: ok = silnik_ai.pobierz(lambda x: (pobierane[m.ident].__setitem__(0, x), na_okno(lambda: [f() for f in list(widoki)] and False)), m, lambda: pobierane[m.ident][1]); e = None
                    except Exception as x: ok, e = None, str(x)   # siec, miejsce, suma kontrolna
                    pobierane.pop(m.ident, None)
                    def koniec():
                        if e: blad(self, _('Nie udało się pobrać modelu'), e)
                        if ok: self.zmien_model(m); self.dymki.add_toast(Adw.Toast(title=m.nazwa + ': ' + _('Gotowe').lower()))
                        [f() for f in list(widoki)]
                    na_okno(koniec)
                threading.Thread(target=praca, daemon=True).start()
            def usun(_x, m=m):
                byl = silnik_ai.model() is m
                if byl: self.silnik.stop()
                silnik_ai.usun(m); self.odswiez_model(); byl and silnik_ai.gotowy() and self.zmien_model(silnik_ai.model()); [f() for f in list(widoki)]
            b.connect('clicked', klik); u.connect('clicked', usun); widoki.append(stan); stan(); b.connect('unrealize', lambda _x, s=stan: s in widoki and widoki.remove(s)); b.connect('realize', lambda _x, s=stan: s in widoki or widoki.append(s))
pobierane, widoki = {}, []

def main():
    if '--w-tle' in sys.argv: silnik_ai.rozgrzej_dysk(); return
    app = Adw.Application(application_id='pl.mistos.asystent', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    def start(a, cl):
        arg = cl.get_arguments()[1:]; okno = getattr(a, 'okno', None)
        if okno is None:
            styl.zaloz(a, STYL); okno = a.okno = Okno(a)
        elif not okno.is_visible(): okno.odswiez_model()
        okno.present(); okno.obudz()
        if '--plik' in arg[:-1]: okno.dodaj_pliki([os.path.abspath(x) for x in arg[arg.index('--plik') + 1:]])
        for p in ('--pytanie', '--tekst'):
            if p in arg[:-1]: x = arg[arg.index(p) + 1]; na_okno(lambda: okno.pytaj(x if p == '--pytanie' else None, x if p == '--tekst' else None) and False); break
        return 0
    app.connect('command-line', start); app.connect('shutdown', lambda a: getattr(a, 'okno', None) and a.okno.silnik.stop()); sys.exit(app.run(sys.argv))
if __name__ == '__main__': main()
