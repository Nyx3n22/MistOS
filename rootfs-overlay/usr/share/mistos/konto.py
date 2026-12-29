"""Strony Ustawien: MistAccount (konto, logowanie, kopia w chmurze) i Skyfold (dysk w chmurze)."""
import os, subprocess, threading, time
from gi.repository import Adw, Gio, GLib, Gtk
import profil
import sklep_profil as P
import skyfold as D
import ustawienia as U
from panele import Panel, wiersz
from tlumaczenia import _
from wspolne import blad, kafelek, lista, na_okno, przelacznik, Wybor

STYL = P.STYL + '''
.mist .konto-duze { padding: 20px; } .mist .konto-nick { font-size: 23px; font-weight: 700; letter-spacing: -.4px; } .mist .konto-poziom { background: var(--window-fg-color); color: var(--window-bg-color); border-radius: 99px; padding: 2px 11px; font-size: 12.5px; font-weight: 700; }
.mist button.konto-boczne { background: transparent; border-radius: 14px; margin: 0 8px 8px; padding: 7px 8px; font-weight: 400; } .mist button.konto-boczne:hover { background: alpha(currentColor, .07); }
'''
def w_watku(okno, praca, po, zle=None):
    def f():
        try: w = praca()
        except Exception as e: t = str(e) or type(e).__name__; na_okno(lambda: (zle or (lambda x: blad(okno, _('Nie udało się'), x)))(t) and False); return   # siec, dysk albo dane: uzytkownik widzi powod
        na_okno(lambda: po(w) and False)
    threading.Thread(target=f, daemon=True).start()
def przycisk(t, f, *k): b = Gtk.Button(label=t, valign=Gtk.Align.CENTER, css_classes=list(k)); b.connect('clicked', lambda _x: f()); return b
def pytaj_haslo(okno, tytul, opis, tak, po, dwa=False):
    """Pole hasla; po(haslo) zwraca tekst bledu albo None. dwa: nowe haslo z powtorzeniem."""
    h = Adw.PasswordEntryRow(title=_('Hasło')); h2 = Adw.PasswordEntryRow(title=_('Powtórz hasło')); g = Adw.PreferencesGroup(); g.add(h); dwa and g.add(h2); zle = Gtk.Label(wrap=True, visible=False, css_classes=['error'], margin_top=10); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(g); v.append(zle)
    d = Adw.AlertDialog(heading=tytul, body=opis, extra_child=v); d.add_response('nie', _('Anuluj')); d.add_response('tak', tak); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_default_response('tak'); d.gotowe = False
    def odp(_d, r):
        if r != 'tak' or d.gotowe: return
        d.gotowe = True; t = h.get_text(); e = _('Hasło musi mieć co najmniej 8 znaków') if dwa and len(t) < 8 else _('Hasła są różne') if dwa and t != h2.get_text() else po(t)
        if e: pytaj_haslo(okno, tytul, e, tak, po, dwa)
    d.connect('response', odp); [x.connect('entry-activated', lambda _x: (odp(d, 'tak'), d.force_close())) for x in ((h2,) if dwa else (h,))]; d.present(okno); h.grab_focus()

def winieta(ikona, tytul, opis, *guziki):
    """Duza ikona, tytul i opis na poczatku strony."""
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=6, margin_bottom=6); v.append(Gtk.Image(icon_name=ikona, pixel_size=84)); v.append(Gtk.Label(label=tytul, wrap=True, justify=Gtk.Justification.CENTER, css_classes=['konto-nick'])); v.append(Gtk.Label(label=opis, wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=52, css_classes=['dim-label']))
    if guziki: b = Adw.WrapBox(child_spacing=8, line_spacing=8, align=.5, margin_top=10); [b.append(x) for x in guziki]; v.append(b)
    g = Adw.PreferencesGroup(); g.add(v); return g
class Konto(Panel):
    TYTUL, OPIS, IKONA = 'MistAccount', 'Jedno konto w całym systemie', 'mistos-konto'
    def buduj(self): self.zakladka('konto', _('Konto')); self.wid = []; self.pokaz_konto(); self.connect('map', lambda _x: self.pokaz_konto())
    def okno(self):
        """Okna edycji i logowania sa wspolne z MistStore; tu dostaja to okno."""
        o = self.get_root(); o.dymki = self.dymki; o.pokaz = lambda *_a, **_k: self.odswiez(); o.konto = self; return o
    def odswiez(self): self.pokaz_konto(); o = self.get_root(); o and hasattr(o, 'pokaz_kto') and o.pokaz_kto()
    def dod(self, g): self.s.add(g); self.wid.append(g); return g
    def pokaz_konto(self):
        for w in self.wid: self.s.remove(w)
        self.wid = []; p = profil.aktywny(); self.zalogowany(p) if p else self.niezalogowany()
    def niezalogowany(self):
        l = profil.lista(); self.dod(winieta('mistos-konto', _('Zaloguj się do MistAccount'), _('Ustawienia działają też bez konta, ale zostają tylko na tym komputerze. Po zalogowaniu masz Skyfold, kopię ustawień w chmurze i osiągnięcia.'), przycisk(_('Nowe konto') if l else _('Załóż konto'), lambda: P.edytuj(self.okno()), 'pill', *(() if l else ('suggested-action',))), przycisk(_('Mam konto na innym komputerze'), self.z_chmury, 'pill')))
        if l:
            g = Adw.PreferencesGroup(title=_('Konta na tym komputerze')); self.dod(g)
            for p in l: r = wiersz(p['nick'], _('z hasłem') if p.get('pin') else '', None, lambda p=p: P.zapytaj_pin(self.okno(), p, lambda: self.wejdz(p['id']))); r.add_prefix(P.awatar(p, 38)); g.add(r)
    def wejdz(self, i): profil.zaloguj(i); self.odswiez()
    def zalogowany(self, p):
        o = self.okno; st = profil.stan(p['id'], False); g = Adw.PreferencesGroup(); r = Adw.PreferencesRow(activatable=False); h = Gtk.Box(spacing=18, css_classes=['konto-duze']); h.append(P.awatar(p, 78)); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER, hexpand=True); a = Gtk.Box(spacing=10); a.append(Gtk.Label(label=p['nick'], xalign=0, ellipsize=3, css_classes=['konto-nick'])); a.append(Gtk.Label(label=_('Poziom {}').format(st['poziom']), css_classes=['konto-poziom'], valign=Gtk.Align.CENTER)); v.append(a); v.append(Gtk.ProgressBar(fraction=st['ulamek'], margin_top=3)); v.append(Gtk.Label(label=_('{} pkt · do następnego poziomu brakuje {}').format(st['punkty'], st['do'] - st['punkty']), xalign=0, wrap=True, css_classes=['dim-label', 'caption'])); h.append(v); r.set_child(h); g.add(r); self.dod(g)
        zd = sum(1 for x in st['osiagniecia'] if x['kiedy']); g = Adw.PreferencesGroup(); self.dod(g); g.add(wiersz(_('Edytuj konto'), _('Nazwa, zdjęcie i kolor'), ('document-edit-symbolic', 'niebieski'), lambda: P.edytuj(o(), p))); g.add(wiersz(_('Zmień hasło') if p.get('pin') else _('Ustaw hasło'), _('Chroni konto i szyfruje kopię w chmurze'), ('dialog-password-symbolic', 'fiolet'), lambda: self.haslo(p))); g.add(wiersz(_('Osiągnięcia'), f'{zd} / {len(st["osiagniecia"])}', ('trophy-symbolic', 'zolty'), lambda: subprocess.Popen(['mistos-ustawienia', 'sklep', '@osiagniecia'], start_new_session=True)))
        self.chmura(p)
        g = Adw.PreferencesGroup(); self.dod(g); g.add(wiersz(_('Wyloguj'), '', ('system-log-out-symbolic', 'czerwony'), lambda: (profil.wyloguj(), self.odswiez())))
    def haslo(self, p, po=None):
        def zapisz(h): P.nowe_haslo(p['id'], h); self.info(_('Hasło zapisane')); po(h) if po else self.odswiez()
        nowe = lambda: pytaj_haslo(self.okno(), _('Nowe hasło'), _('Zapamiętaj je. Bez hasła nie da się otworzyć kopii w chmurze i nikt go nie odzyska.'), _('Zapisz'), zapisz, True)
        P.zapytaj_pin(self.okno(), p, lambda: GLib.timeout_add(250, lambda: nowe() and False)) if p.get('pin') else nowe()
    def chmura(self, p):
        import konto_chmura as C; jest = D.polaczony() and D.dostep(); wl = jest and C.wlaczone(p['id']); g = Adw.PreferencesGroup(title=_('Kopia w chmurze'), description=_('Ustawienia, wygląd, tapeta, osiągnięcia i lista programów. Kopia jest zaszyfrowana Twoim hasłem.')); self.dod(g)
        if not jest: g.add(wiersz(_('Połącz Skyfold'), _('Kopia konta potrzebuje dysku w chmurze'), ('mistos-skyfold-symbolic', 'niebieski'), lambda: self.get_root().otworz('skyfold'))); return
        r = Adw.SwitchRow(title=_('Zapisuj konto w Skyfold'), subtitle=_('Kopia robi się sama, gdy coś zmienisz'), active=wl); r.add_prefix(kafelek('mistos-skyfold-symbolic', 'niebieski')); g.add(r)
        def zmiana(r, _x):
            if not r.get_active(): C.wylacz(p['id']); self.odswiez(); return
            def z_haslem(h): C.wlacz(p['id'], h); self.kopiuj()
            if p.get('pin'): pytaj_haslo(self.okno(), _('Podaj hasło konta'), _('Posłuży do zaszyfrowania kopii.'), _('Włącz'), lambda h: z_haslem(h) if profil.pasuje(p, h) else _('Złe hasło'))
            else: self.haslo(p, z_haslem)
            GLib.timeout_add(400, lambda: r.handler_block(uid) or r.set_active(C.wlaczone(p['id'])) or r.handler_unblock(uid) or False)
        uid = r.connect('notify::active', zmiana)
        if wl:
            k = D.konf().get('kopia', {}); k = k.get('kiedy') if k.get('id') == p['id'] else None; w = wiersz(_('Ostatnia kopia'), GLib.DateTime.new_from_unix_local(k).format('%-d.%m.%Y, %H:%M') if k else _('jeszcze nie było'), ('document-save-symbolic', 'zielony')); w.add_suffix(przycisk(_('Zapisz teraz'), self.kopiuj)); g.add(w)
        g.add(wiersz(_('Przywróć ustawienia z kopii'), _('Także z innego komputera'), ('document-revert-symbolic', 'morski'), self.z_chmury))
    def kopiuj(self): import konto_chmura as C; self.info(_('Zapisuję kopię…')); w_watku(self.get_root(), lambda: C.wyslij(True), lambda _w: (self.info(_('Kopia zapisana')), self.odswiez()))
    def z_chmury(self):
        """Logowanie kontem z innego komputera: lista kopii, haslo, przywrocenie."""
        if not D.polaczony():
            d = Adw.AlertDialog(heading=_('Najpierw połącz chmurę'), body=_('Konto z innego komputera leży w Twojej chmurze. Wybierz tę samą chmurę, co tam, a potem wpiszesz hasło konta.')); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Wybierz chmurę')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED)
            def dalej(_d, r):
                if r != 'tak': return
                o = self.get_root(); o.otworz('skyfold'); s = o.gotowe['skyfold']; s.po_polaczeniu = lambda: (o.otworz('konto'), self.z_chmury()); s.rysuj()
            d.connect('response', dalej); d.present(self.get_root()); return
        import konto_chmura as C; self.info(_('Szukam kont w chmurze…')); w_watku(self.get_root(), C.kopie, self.lista_kopii)
    def lista_kopii(self, k):
        if not k: self.info(_('W tej chmurze nie ma jeszcze kopii konta')); return
        g = Adw.PreferencesGroup(margin_top=6, margin_bottom=18, margin_start=16, margin_end=16); d = Adw.Dialog(title=_('Wybierz kopię'), content_width=440); w = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=g, propagate_natural_height=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); w.add_top_bar(Adw.HeaderBar()); d.set_child(w)
        for h, dane in k: r = wiersz(h.get('nick') or '?', _('{} · {}').format(h.get('komputer', ''), GLib.DateTime.new_from_unix_local(int(h.get('kiedy', 0))).format('%-d.%m.%Y, %H:%M')), None, lambda h=h, x=dane: (d.close(), GLib.timeout_add(300, lambda: self.przywroc(h, x) and False))); r.add_prefix(P.awatar({'nick': h.get('nick') or '?', 'kolor': h.get('kolor') or 'niebieski'}, 38)); g.add(r)
        d.present(self.get_root())
    def przywroc(self, h, dane):
        import konto_chmura as C
        def z(haslo): self.info(_('Przywracam…')); w_watku(self.get_root(), lambda: C.przywroc(dane, haslo), gotowe, lambda t: pytaj_haslo(self.okno(), h['nick'], _('Złe hasło'), _('Zaloguj się'), z) if t == 'ZleHaslo' else blad(self.get_root(), _('Nie udało się'), t))
        def gotowe(brak):
            self.odswiez(); self.info(_('Zalogowano. Ustawienia wróciły.'))
            if not brak: return
            d = Adw.AlertDialog(heading=_('Zainstalować też programy?'), body=_('Na poprzednim komputerze było {} programów, których tu nie ma. Zainstalują się w tle z MistStore.').format(len(brak))); d.add_response('nie', _('Nie teraz')); d.add_response('tak', _('Zainstaluj')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.connect('response', lambda _d, r: r == 'tak' and (subprocess.Popen(['flatpak', 'install', '--user', '-y', '--noninteractive', 'flathub', *brak], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), self.info(_('Instaluję programy w tle')))); d.present(self.get_root())
        pytaj_haslo(self.okno(), h.get('nick') or '?', _('Hasło konta z komputera {}').format(h.get('komputer', '')), _('Zaloguj się'), z)

class Skyfold(Panel):
    TYTUL, OPIS, IKONA = 'Skyfold', 'Twoje pliki w chmurze i na każdym komputerze', 'mistos-skyfold'
    def buduj(self): self.zakladka('stan', 'Skyfold'); self.wid = []; self.tryb = None; self.connect('map', lambda _x: self.rysuj()); self.connect('unmap', lambda _x: setattr(self, 'po_polaczeniu', None)); self.rysuj(); self.co(1500, self.zywe)
    def dod(self, g): self.s.add(g); self.wid.append(g); return g
    def rysuj(self):
        for w in self.wid: self.s.remove(w)
        self.wid = []; self.pyt = None; self.tryb = self.jaki(); {'login': self.zaloguj, 'obce': self.obce, 'stan': self.polaczony, 'wybor': self.wybor}[self.tryb]()
    po_polaczeniu = None
    def jaki(self):
        """Skyfold nalezy do konta: bez zalogowania albo na innym koncie nie ma do niego dostepu."""
        p = profil.aktywny()
        if self.po_polaczeniu and not D.polaczony(): return 'wybor'   # logowanie kontem z chmury
        return 'login' if not p else 'wybor' if not D.polaczony() else 'stan' if D.konf().get('konto') in (None, p['id']) else 'obce'
    def zaloguj(self): self.dod(winieta('mistos-skyfold', _('Skyfold wymaga MistAccount'), _('Zaloguj się, żeby mieć te same pliki na każdym komputerze. Pliki z folderu Skyfold zostają na miejscu, ale bez konta się nie synchronizują.'), przycisk(_('Zaloguj się'), lambda: self.get_root().otworz('konto'), 'pill', 'suggested-action')))
    def obce(self): n = next((x['nick'] for x in profil.lista() if x['id'] == D.konf().get('konto')), '?'); self.dod(winieta('mistos-skyfold', _('Ten Skyfold należy do konta {}').format(n), _('Zaloguj się na to konto, żeby z niego korzystać. Na jednym koncie w komputerze działa jeden Skyfold.'), przycisk(_('Zmień konto'), lambda: self.get_root().otworz('konto'), 'pill', 'suggested-action')))
    # ------------------------------------------------ laczenie
    def wybor(self):
        self.dod(winieta('mistos-skyfold', _('Dysk w chmurze'), _('Folder Skyfold ma te same pliki na każdym komputerze. Leżą w chmurze, którą wybierzesz, a MistOS ich nie widzi.'))); g = Adw.PreferencesGroup(title=_('Gdzie trzymać pliki')); self.dod(g)
        for k, (n, o, ik, kol, _w) in D.CHMURY.items(): g.add(wiersz(n, o, (ik, kol), lambda k=k: self.wybierz(k)))
    def wybierz(self, k):
        if k == 'folder':
            def koniec(d, r):
                try: self.lacz(k, {'folder': d.select_folder_finish(r).get_path()})
                except GLib.Error: pass   # anulowano
            Wybor(title=_('Wybierz pendrive albo folder na dysku sieciowym')).select_folder(self.get_root(), None, koniec); return
        if D.CHMURY[k][4] and k != 'google': self.lacz(k, {}); return
        P_ = {'nextcloud': (('adres', _('Adres, np. chmura.example.com'), False), ('nazwa', _('Nazwa użytkownika'), False), ('haslo', _('Hasło aplikacji'), True)), 'webdav': (('adres', _('Adres, np. https://nas.local/dav'), False), ('nazwa', _('Nazwa użytkownika'), False), ('haslo', _('Hasło'), True)), 'sftp': (('adres', _('Adres serwera, np. 192.168.1.10'), False), ('nazwa', _('Nazwa użytkownika'), False), ('haslo', _('Hasło'), True)), 'google': (('id', 'Client ID', False), ('sekret', 'Client secret', True))}[k]
        op = {'nextcloud': _('Hasło aplikacji utworzysz w Nextcloud: Ustawienia, Bezpieczeństwo.'), 'google': _('Google wycofuje wspólny klucz dla takich programów, więc potrzebny jest własny. Utworzysz go za darmo w Google Cloud Console: włącz Google Drive API i załóż klucz OAuth typu „Desktop app”.'), 'sftp': _('Skyfold zapamięta klucz tego serwera i nie połączy się z podstawionym.')}.get(k, '')
        g = Adw.PreferencesGroup(); e = {}
        for i, t, taj in P_: e[i] = Adw.PasswordEntryRow(title=t) if taj else Adw.EntryRow(title=t); g.add(e[i])
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); v.append(g); k == 'google' and v.append(Gtk.LinkButton(uri='https://rclone.org/drive/#making-your-own-client-id', label=_('Instrukcja krok po kroku')))
        d = Adw.AlertDialog(heading=D.CHMURY[k][0], body=op, extra_child=v); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Połącz')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_default_response('tak'); spr = lambda *_x: d.set_response_enabled('tak', all(x.get_text().strip() for x in e.values())); [x.connect('changed', spr) for x in e.values()]; spr(); d.connect('response', lambda _d, r: r == 'tak' and self.lacz(k, {i: x.get_text() for i, x in e.items()})); d.present(self.get_root())
    def lacz(self, k, pola):
        s = Adw.StatusPage(title=D.CHMURY[k][0], description=_('Łączę się…'), child=Adw.Spinner(width_request=40, height_request=40)); w = Adw.ToolbarView(content=s); w.add_top_bar(Adw.HeaderBar(show_title=False)); d = Adw.Dialog(child=w, content_width=420, content_height=320); d.connect('closed', lambda _x: D.przerwij_logowanie()); d.present(self.get_root())
        def gotowe(_w):
            d.force_close(); po, self.po_polaczeniu = self.po_polaczeniu, None; self.rysuj()
            if po: po()
            else: profil.dodaj('skyfold'); self.info(_('Połączono. Folder Skyfold jest w Plikach.'))
        def zle(t): s.set_child(None); s.set_title(_('Nie udało się połączyć')); s.set_description(GLib.markup_escape_text(t)); s.set_icon_name('dialog-warning-symbolic')
        w_watku(self.get_root(), lambda: D.polacz(k, pola, lambda t: na_okno(s.set_description, t)), gotowe, zle)
    # ------------------------------------------------ stan
    def polaczony(self):
        k = D.konf(); n, _o, ik, kol, _w = D.CHMURY[k['rodzaj']]; g = Adw.PreferencesGroup(); self.dod(g); self.st = Adw.ActionRow(title=''); self.st_i = kafelek('content-loading-symbolic', 'szary'); self.st.add_prefix(self.st_i); self.st_kol = 'szary'; self.b_teraz = przycisk(_('Synchronizuj'), lambda: D.sygnal(D.signal.SIGUSR1)); self.st.add_suffix(self.b_teraz); g.add(self.st); self.zaj = Adw.ActionRow(title=n, subtitle=GLib.markup_escape_text(k.get('opis', ''))); self.zaj.add_prefix(kafelek(ik, kol)); g.add(self.zaj); g.add(wiersz(_('Otwórz folder Skyfold'), '', ('folder-symbolic', 'zolty'), lambda: subprocess.Popen(['nautilus', D.FOLDER], start_new_session=True)))
        self.pyt = Adw.PreferencesGroup(visible=False); self.dod(self.pyt); self.pyt_r = Adw.ActionRow(); self.pyt_r.add_prefix(kafelek('dialog-question-symbolic', 'pomarancz')); self.pyt.add(self.pyt_r); q = Adw.ActionRow(); q.add_suffix(przycisk(_('Przywróć pliki'), lambda: self.decyzja('przywroc'), 'suggested-action')); q.add_suffix(przycisk(_('Usuń wszędzie'), lambda: self.decyzja('usun'), 'destructive-action')); self.pyt.add(q)
        self.znikl = Adw.PreferencesGroup(visible=False); self.dod(self.znikl); z = wiersz(_('Utwórz folder w chmurze od nowa'), _('Pliki z tego komputera wyślą się jeszcze raz'), ('mistos-skyfold-symbolic', 'pomarancz')); z.add_suffix(przycisk(_('Utwórz'), lambda: w_watku(self.get_root(), D.odtworz, lambda _w: self.zywe()))); self.znikl.add(z)
        g = Adw.PreferencesGroup(title=_('Synchronizacja')); self.dod(g); g.add(przelacznik(_('Wstrzymaj'), _('Pliki zostają, ale nic się nie wysyła ani nie pobiera'), k.get('wstrzymany', False), lambda w: D.zmien(wstrzymany=w), ik=('media-playback-pause-symbolic', 'szary'))); g.add(przelacznik(_('Oszczędzaj dane'), _('Nie synchronizuj przez internet z telefonu'), k.get('oszczedzaj', False), lambda w: D.zmien(oszczedzaj=w), ik=('network-cellular-symbolic', 'zielony'))); k['rodzaj'] != 'folder' and g.add(lista(_('Najwyższa prędkość'), [(0, _('Bez limitu')), (500, '500 KB/s'), (1000, '1 MB/s'), (5000, '5 MB/s')], k.get('limit', 0), lambda w: D.zmien(limit=int(w)), ik=('network-transmit-receive-symbolic', 'niebieski')))
        g = Adw.PreferencesGroup(title=_('Pliki')); self.dod(g); g.add(wiersz(_('Poprzednie wersje'), _('Usunięte i zmienione pliki z ostatnich 30 dni'), ('document-open-recent-symbolic', 'fiolet'), lambda: (os.makedirs(D.WERSJE, exist_ok=True), subprocess.Popen(['nautilus', D.WERSJE], start_new_session=True)))); g.add(wiersz(_('Rozłącz'), _('Pliki zostaną na komputerze i w chmurze'), ('window-close-symbolic', 'czerwony'), self.rozlacz)); self.zywe()
        def zajete(w):
            u, c = w
            if u is not None and self.tryb == 'stan': self.zaj.set_subtitle(GLib.markup_escape_text(' · '.join(x for x in (k.get('opis', ''), _('{} z {}').format(GLib.format_size(u), GLib.format_size(c)) if c else _('zajęte {}').format(GLib.format_size(u))) if x)))
        w_watku(self.get_root(), D.miejsce, zajete, lambda _t: None)
    def zywe(self):
        if self.jaki() != self.tryb: self.rysuj(); return
        if self.tryb != 'stan': return
        d = D.stan(); ik, kol, t = D.opis_stanu(d); self.st.set_title(GLib.markup_escape_text(t)); self.st.set_subtitle(_('Pliki: {}').format(d['plikow']) if d.get('plikow') is not None else ''); self.st_i.set_from_icon_name(ik); self.st_i.remove_css_class('bg-' + self.st_kol); self.st_i.add_css_class('bg-' + kol); self.st_kol = kol; self.b_teraz.set_sensitive(d.get('stan') not in ('praca', 'wstrzymany')); self.pyt.set_visible(d.get('stan') == 'pytanie'); self.znikl.set_visible(bool(d.get('znikl')))
        if d.get('stan') == 'pytanie': self.pyt_r.set_title(_('Zniknęło {} z {} plików').format(d.get('ile'), d.get('z'))); self.pyt_r.set_subtitle(_('Usunięto je na tym komputerze. Usunąć je też w chmurze?') if d.get('co') == 'usun_tam' else _('Usunięto je w chmurze. Usunąć je też na tym komputerze?'))
    def decyzja(self, co): D.decyzja(co); self.pyt.set_visible(False)
    def rozlacz(self):
        d = Adw.AlertDialog(heading=_('Rozłączyć Skyfold?'), body=_('Pliki zostaną w folderze i w chmurze, ale przestaną się synchronizować.')); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Rozłącz')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE); d.connect('response', lambda _d, r: r == 'tak' and w_watku(self.get_root(), D.rozlacz, lambda _w: self.rysuj())); d.present(self.get_root())
