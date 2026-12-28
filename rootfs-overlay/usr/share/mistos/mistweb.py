#!/usr/bin/python3
"""MistWeb: przegladarka MistOS na silniku WebKit. Karty, zakladki, historia, pobieranie, blokowanie reklam, okna prywatne."""
import glob, os, re, sys, threading, time, urllib.parse
if not glob.glob('/dev/dri/renderD*'): os.environ.setdefault('WEBKIT_DISABLE_DMABUF_RENDERER', '1')   # bez karty 3D ta sciezka tylko spowalnia
import gi
for m, w in (('Gtk', '4.0'), ('Adw', '1'), ('WebKit', '6.0')): gi.require_version(m, w)
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango, WebKit
import mistweb_dane as D
import mistweb_strony as S
import profil
import silnik_ai
import styl
from tlumaczenia import _
from wspolne import zapytaj_ai, Wybor

BEZ_KARTY = 'WEBKIT_DISABLE_DMABUF_RENDERER' in os.environ
STYL = """
.web tabbar .box { background: transparent; box-shadow: none; padding: 5px 4px; } .web tabbar tab { border-radius: 10px; min-height: 26px; } .web tabbar { background: transparent; }
.web .pasek { padding: 2px 8px 7px; } .web .pasek button { min-width: 34px; min-height: 34px; padding: 0 8px; border-radius: 10px; }
.web entry.adres { border-radius: 99px; min-height: 36px; background: alpha(currentColor, .07); border: none; padding: 0 6px 0 10px; font-size: 14.5px; } .web entry.adres:focus-within { background: var(--view-bg-color); }
.web entry.adres > progress > trough > progress { background: var(--accent-bg-color); border-radius: 99px; min-height: 2px; }
.web .zakladki { padding: 0 8px 6px; } .web .zakladki button { padding: 3px 11px; border-radius: 9px; font-weight: 500; font-size: 13px; min-height: 24px; }
.web .dymek-stanu { background: var(--popover-bg-color); border-radius: 0 9px 0 0; padding: 4px 12px; font-size: 13px; box-shadow: 0 0 0 1px alpha(currentColor, .1); }
.web.prywatne headerbar, .web.prywatne .pasek, .web.prywatne .zakladki { background: #2b2933; color: #f2f0fa; } .web.prywatne entry.adres, .web.prywatne entry.adres:focus-within { background: rgba(255,255,255,.13); color: #f2f0fa; } .web .znak-prywatne { background: alpha(currentColor, .14); border-radius: 99px; padding: 4px 12px; font-size: 13px; font-weight: 600; }
.web .podpowiedz { padding: 7px 10px; } .web .podpowiedz .url { font-size: 13px; opacity: .6; }
.web .pobranie { padding: 9px 4px; }
"""
def ikona(n, opis, klik=None, **kw):
    b = Gtk.Button(icon_name=n, tooltip_text=opis, **kw); b.add_css_class('flat'); klik and b.connect('clicked', lambda _b: klik()); return b
def ladny(u): return urllib.parse.unquote(re.sub(r'^https?://(www\.)?', '', u)).rstrip('/') if u.startswith('http') else '' if u.startswith('mist:') else u

class Karta(Gtk.Overlay):
    """Jedna strona: widok WebKit i napis z adresem linku pod kursorem."""
    def __init__(self, okno, rodzic=None):
        super().__init__(); self.okno, self.app = okno, okno.app; self.tytul_bledu = None; self.pomin = False; self.tls = None; self.zablokowane = False
        self.ucm = WebKit.UserContentManager(); kw = {'related_view': rodzic} if rodzic else {'network_session': okno.sesja, 'web_context': self.app.kontekst}
        self.w = w = WebKit.WebView(user_content_manager=self.ucm, settings=self.app.opcje, vexpand=True, hexpand=True, **kw); self.set_child(w); self.filtruj(); w.connect('run-file-chooser', self.wyslij_plik)
        self.stan = Gtk.Label(halign=Gtk.Align.START, valign=Gtk.Align.END, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=80, visible=False, can_target=False); self.stan.add_css_class('dymek-stanu'); self.add_overlay(self.stan)
        for s, f in (('notify::title', self.zmiana), ('notify::uri', self.zmiana), ('notify::favicon', self.zmiana), ('notify::is-loading', self.zmiana), ('notify::estimated-load-progress', self.zmiana), ('notify::is-playing-audio', self.zmiana), ('load-changed', self.ladowanie), ('load-failed', self.blad), ('load-failed-with-tls-errors', self.zly_certyfikat), ('decide-policy', self.decyzja),
                     ('create', self.nowe_okno), ('close', lambda _w: okno.zamknij(self)), ('permission-request', self.zgoda), ('enter-fullscreen', lambda _w: okno.pelny(True)), ('leave-fullscreen', lambda _w: okno.pelny(False)), ('mouse-target-changed', self.nad_linkiem), ('web-process-terminated', self.padla)): w.connect(s, f)
    def wyslij_plik(self, w, pyt):
        """Strona prosi o plik (np. zdjecie profilowe): okno wyboru MistOS zamiast okna GTK."""
        d = Wybor(); f = pyt.get_mime_types_filter(); f and (f.get_name() or f.set_name(_('Pasujące pliki')), d.set_default_filter(f))
        def koniec(d, r):
            try: l = d.open_multiple_finish(r); pyt.select_files([x.get_path() for x in l if x.get_path()])
            except GLib.Error: pyt.cancel()
        (d.open_multiple if pyt.get_select_multiple() else d.open)(self.get_root(), None, koniec); return True
    def filtruj(self):
        """Blokowanie reklam: w ustawieniach dla wszystkich stron, tarcza przy adresie dla jednej."""
        self.ucm.remove_all_filters(); self.reklamy = self.app.ust['reklamy'] and self.app.dane.strona(D.host(self.adres()), 'reklamy') is not False
        if self.reklamy: [self.ucm.add_filter(f) for f in self.app.filtry]
    def adres(self): return self.w.get_uri() or ''
    def zmiana(self, _w, co):
        if co.name == 'title' and self.w.get_title() not in (None, '', self.tytul_bledu) and not self.okno.prywatne: self.app.dane.tytul(self.adres(), self.w.get_title())   # tytul przychodzi czesto po wczytaniu strony
        self.okno.odswiez_karte(self)
    def ladowanie(self, w, etap):
        u = self.adres()
        if etap == WebKit.LoadEvent.STARTED: self.tls = None
        if etap == WebKit.LoadEvent.COMMITTED:
            h = D.host(u); z = self.app.dane.strona(h, 'zoom') if h else None; w.set_zoom_level(z or 1.0); chce = self.app.ust['reklamy'] and self.app.dane.strona(h, 'reklamy') is not False
            if chce != self.reklamy: self.filtruj()
        if etap == WebKit.LoadEvent.COMMITTED and self is self.okno.k() and self.okno.szukajka.get_search_mode(): self.okno.szukajka.set_search_mode(False)
        if etap == WebKit.LoadEvent.FINISHED:
            if self.pomin: self.pomin = False   # strona bledu nie trafia do historii
            elif not self.okno.prywatne and u.startswith('http'): (self.app.dane.odwiedzono(u, w.get_title()), profil.dodaj('strony'))
        self.okno.odswiez_karte(self)
    def pokaz_blad(self, tytul, opis, adres, szczegoly='', mimo=False): self.tytul_bledu = tytul; self.pomin = True; self.w.load_alternate_html(S.blad(tytul, opis, adres, szczegoly, mimo), adres, None)
    def blad(self, _w, _e, adres, b):
        if b.matches(WebKit.NetworkError.quark(), WebKit.NetworkError.CANCELLED) or b.matches(WebKit.PolicyError.quark(), WebKit.PolicyError.FRAME_LOAD_INTERRUPTED_BY_POLICY_CHANGE) or b.domain == 'WebKitPolicyError' or b.domain == 'webkit-policy-error-quark': return False
        siec = Gio.NetworkMonitor.get_default().get_network_available()
        self.pokaz_blad(_('Nie można otworzyć strony') if siec else _('Brak internetu'), _('Sprawdź, czy adres jest dobrze wpisany. Strona może też mieć chwilową awarię.') if siec else _('Połącz się z siecią i spróbuj ponownie.'), adres, b.message); return True
    def zly_certyfikat(self, _w, adres, cert, bledy):
        self.tls = (adres, cert); self.pokaz_blad(_('To połączenie nie jest bezpieczne'), _('Certyfikat tej strony jest nieważny albo podrobiony. Ktoś może próbować przechwycić to, co wpisujesz, na przykład hasło albo numer karty.'), adres, ', '.join(bledy.value_nicks or []), True); return True
    def decyzja(self, _w, d, rodzaj):
        if rodzaj == WebKit.PolicyDecisionType.RESPONSE:
            if d.is_mime_type_supported() or not d.is_main_frame_main_resource(): return False
            d.download(); return True
        a = d.get_navigation_action(); u = a.get_request().get_uri() or ''
        if u.startswith('mist:szukaj'):
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query).get('q', [''])[0]; d.ignore(); q.strip() and self.w.load_uri(D.adres(q, self.app.ust['wyszukiwarka'])); return True
        if u == 'mist:mimo':
            d.ignore()
            if self.tls: adres, cert = self.tls; self.okno.sesja.allow_tls_certificate_for_host(cert, urllib.parse.urlsplit(adres).hostname); self.w.load_uri(adres)
            return True
        if u.startswith('mist:') and self.adres() and not self.adres().startswith('mist:') and a.get_navigation_type() == WebKit.NavigationType.LINK_CLICKED and u != 'mist:start': d.ignore(); return True
        if a.get_navigation_type() == WebKit.NavigationType.LINK_CLICKED and (a.get_mouse_button() == 2 or a.get_modifiers() & Gdk.ModifierType.CONTROL_MASK): d.ignore(); self.okno.karta(u, w_tle=True, po=self); return True
        if not re.match(r'^(https?|about|blob|data|file|mist|javascript|ws|wss):', u, re.I) and ':' in u:   # np. mailto:, steam:, discord:
            d.ignore()
            if a.is_user_gesture(): self.okno.pytaj_program(u)
            return True
        return False
    def nowe_okno(self, _w, a):
        if not a.is_user_gesture():
            if not self.zablokowane: self.zablokowane = True; t = Adw.Toast(title=_('Zablokowano wyskakujące okno'), button_label=_('Otwórz')); u = a.get_request().get_uri(); t.connect('button-clicked', lambda _t: self.okno.karta(u)); self.okno.dymki.add_toast(t)
            return None
        return self.okno.karta(None, po=self, rodzic=self.w).w
    def zgoda(self, _w, z):
        """Kamera, mikrofon, polozenie, powiadomienia: zawsze pytamy, odpowiedz zapamietana dla strony (nie w oknie prywatnym)."""
        h = D.host(self.adres()); R = WebKit
        if isinstance(z, R.UserMediaPermissionRequest):
            w, a = R.user_media_permission_is_for_video_device(z), R.user_media_permission_is_for_audio_device(z); kl, co = ('kamera' if w else 'mikrofon'), _('kamery i mikrofonu') if w and a else _('kamery') if w else _('mikrofonu')
        elif isinstance(z, R.GeolocationPermissionRequest): kl, co = 'miejsce', _('położenia tego komputera')
        elif isinstance(z, R.NotificationPermissionRequest): kl, co = 'powiadomienia', _('powiadomień')
        elif isinstance(z, R.ClipboardPermissionRequest): kl, co = 'schowek', _('schowka')
        elif isinstance(z, R.PointerLockPermissionRequest): z.allow(); return True
        elif isinstance(z, R.WebsiteDataAccessPermissionRequest): z.deny(); return True
        else: z.deny(); return True
        b = self.app.dane.strona(h, kl)
        if b is not None: (z.allow if b else z.deny)(); return True
        d = Adw.AlertDialog(heading=h, body=_('Strona chce używać: {}.').format(co)); d.add_response('nie', _('Nie pozwalaj')); d.add_response('tak', _('Pozwól')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_close_response('nie')
        def odp(_d, r):
            (z.allow if r == 'tak' else z.deny)()
            if not self.okno.prywatne: self.app.dane.strona(h, kl, r == 'tak', True)
        d.connect('response', odp); d.present(self.okno); return True
    def nad_linkiem(self, _w, h, _m): u = h.get_link_uri() if h.context_is_link() else ''; self.stan.set_label(urllib.parse.unquote(u or '')); self.stan.set_visible(bool(u))
    def padla(self, _w, powod):
        if powod != WebKit.WebProcessTerminationReason.TERMINATED_BY_API: self.pokaz_blad(_('Ta strona przestała działać'), _('Zabrakło jej pamięci albo trafiła na błąd. Pozostałe karty działają dalej.'), self.adres())

class Okno(Adw.ApplicationWindow):
    def __init__(self, app, prywatne=False):
        super().__init__(application=app, title='MistWeb', width_request=360, height_request=300); styl.rozmiar_okna(self, 1180, 800); self.app, self.prywatne = app, prywatne
        for k in ['mist', 'web'] + (['prywatne'] if prywatne else []): self.add_css_class(k)
        self.sesja = app.prywatna() if prywatne else app.sesja; self.zamkniete = []; self.pelnoekran = False
        self.karty = Adw.TabView(vexpand=True); self.karty.connect('notify::selected-page', lambda *_x: self.odswiez()); self.karty.connect('close-page', self.zamykana); self.karty.connect('create-window', lambda _v: self.nowe(self.prywatne).karty)
        self.karty.connect('page-attached', lambda _v, p, _n: setattr(p.get_child(), 'okno', self)); m = Gio.Menu(); [m.append(n, 'win.' + a) for n, a in ((_('Powiel kartę'), 'powiel'), (_('Zamknij pozostałe'), 'zamknij-inne'))]; self.karty.set_menu_model(m)
        t = Adw.TabBar(view=self.karty, autohide=False, expand_tabs=False, hexpand=True); t.set_end_action_widget(ikona('list-add-symbolic', _('Nowa karta (Ctrl+T)'), lambda: self.karta(fokus=True)))
        b = Gtk.Box(); prywatne and b.append(Gtk.Label(label=_('Prywatne'), valign=Gtk.Align.CENTER, css_classes=['znak-prywatne']))   # Adw.HeaderBar trzyma karty na srodku i zostawia pusty rog z lewej
        for x in (Gtk.WindowControls(side=Gtk.PackType.START), t, Gtk.WindowControls(side=Gtk.PackType.END)): b.append(x)
        g = Gtk.Box(css_name='headerbar'); g.append(Gtk.WindowHandle(child=b, hexpand=True))
        # pasek z adresem
        self.wst, self.dal, self.odn = ikona('go-previous-symbolic', _('Wstecz'), lambda: self.w() and self.w().go_back()), ikona('go-next-symbolic', _('Dalej'), lambda: self.w() and self.w().go_forward()), ikona('view-refresh-symbolic', _('Odśwież'), self.odswiez_strone)
        self.pole = Gtk.Entry(hexpand=True, placeholder_text=_('Szukaj albo wpisz adres'), input_purpose=Gtk.InputPurpose.URL); self.pole.add_css_class('adres'); self.pole.connect('activate', lambda _e: self.idz()); self.pole.connect('icon-press', self.ikona_pola); self.pole.connect('changed', self.podpowiadaj)
        f = Gtk.EventControllerFocus(); f.connect('enter', self.fokus_pola); f.connect('leave', lambda _f: (self.pop.popdown(), GLib.idle_add(self.odswiez))); self.pole.add_controller(f); kl = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); kl.connect('key-pressed', self.klawisz_pola); self.pole.add_controller(kl)
        self.lp = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE); self.lp.connect('row-activated', lambda _l, r: self.idz(r.url)); self.pop = Gtk.Popover(child=self.lp, autohide=False, has_arrow=False, can_focus=False, position=Gtk.PositionType.BOTTOM); self.pop.set_parent(self.pole)
        self.tarcza = ikona('security-high-symbolic', _('Blokowanie reklam na tej stronie'), self.przelacz_reklamy); self.gwiazda = ikona('non-starred-symbolic', _('Dodaj do zakładek (Ctrl+D)'), self.zakladka)
        self.ai = ikona('mistos-ai', _('Streść stronę w MistAI'), self.stresc); self.ai.set_visible(silnik_ai.gotowy())
        self.pob = Gtk.MenuButton(icon_name='folder-download-symbolic', tooltip_text=_('Pobrane'), visible=False); self.pob.add_css_class('flat'); self.lista_pob = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, width_request=340); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=380, child=self.lista_pob); self.pob.set_popover(Gtk.Popover(child=s))
        self.menu = Gtk.MenuButton(icon_name='open-menu-symbolic', tooltip_text=_('Menu')); self.menu.add_css_class('flat'); self.menu.set_menu_model(self.zrob_menu()); p = Gtk.Box(spacing=3); p.add_css_class('pasek')
        for x in (self.wst, self.dal, self.odn, self.pole, self.tarcza, self.gwiazda, self.ai, self.pob, self.menu): p.append(x)
        self.zakl = Gtk.Box(spacing=2); self.zakl.add_css_class('zakladki'); self.przew = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER, hscrollbar_policy=Gtk.PolicyType.EXTERNAL, child=self.zakl)
        # szukanie na stronie
        self.sz = Gtk.SearchEntry(placeholder_text=_('Znajdź na stronie'), width_request=280); self.sz.connect('search-changed', lambda _e: self.znajdz()); self.sz.connect('activate', lambda _e: self.w().get_find_controller().search_next()); self.sz.connect('stop-search', lambda _e: self.szukajka.set_search_mode(False)); self.sz_ile = Gtk.Label(); self.sz_ile.add_css_class('dim-label'); b = Gtk.Box(spacing=6); b.append(self.sz)
        b.append(ikona('go-up-symbolic', _('Poprzednie'), lambda: self.w().get_find_controller().search_previous())); b.append(ikona('go-down-symbolic', _('Następne'), lambda: self.w().get_find_controller().search_next())); b.append(self.sz_ile); self.szukajka = Gtk.SearchBar(child=b, show_close_button=True); self.szukajka.connect('notify::search-mode-enabled', lambda x, _p: None if x.get_search_mode() else self.w() and self.w().get_find_controller().search_finish())
        self.dymki = Adw.ToastOverlay(child=self.karty); self.rama = Adw.ToolbarView(content=self.dymki, top_bar_style=Adw.ToolbarStyle.RAISED_BORDER)
        for x in (g, p, self.przew): self.rama.add_top_bar(x)
        self.rama.add_bottom_bar(self.szukajka); self.set_content(self.rama); self.skroty(); self.pokaz_zakladki(); self.connect('close-request', self.zamykanie)
    # ------------------------------------------------ karty
    def k(self): p = self.karty.get_selected_page(); return p.get_child() if p else None
    def w(self): k = self.k(); return k.w if k else None
    def karta(self, adres='mist:start', w_tle=False, po=None, rodzic=None, fokus=False):
        k = Karta(self, rodzic); s = self.karty.get_page(po) if po else None; p = self.karty.add_page(k, s) if s else self.karty.append(k); p.set_title(_('Nowa karta'))
        if adres: k.w.load_uri(adres)
        if not w_tle: self.karty.set_selected_page(p)
        if not w_tle: GLib.idle_add(lambda: (self.pole if fokus or adres == 'mist:start' else k.w).grab_focus() and False)
        return k
    def zamknij(self, k):
        if k.get_parent(): self.karty.close_page(self.karty.get_page(k))
    def zamykana(self, v, p):
        u = p.get_child().adres(); u.startswith('http') and self.zamkniete.append(u); v.close_page_finish(p, True)
        if not v.get_n_pages(): GLib.idle_add(lambda: self.close() and False)
        return True
    def zamykanie(self, _o):
        if not self.prywatne: self.app.ust.zapisz(karty=self.adresy() if self.app.ust['przywracaj'] else [])
        if self.app.pobierane and not any(o is not self for o in self.app.get_windows()):
            d = Adw.AlertDialog(heading=_('Trwa pobieranie'), body=_('Zamknięcie przeglądarki przerwie pobieranie plików.')); d.add_response('nie', _('Zostaw')); d.add_response('tak', _('Zamknij i przerwij')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE)
            def odp(_d, r):
                if r == 'tak': [x.cancel() for x in list(self.app.pobierane)]; self.app.pobierane.clear(); self.close()
            d.connect('response', odp); d.present(self); return True
        return False
    def adresy(self): return [u for i in range(self.karty.get_n_pages()) if (u := self.karty.get_nth_page(i).get_child().adres()).startswith('http')]
    def nowe(self, prywatne=False): o = Okno(self.app, prywatne); o.present(); return o
    def odswiez_karte(self, k):
        if not k.get_parent(): return
        p = self.karty.get_page(k); w = k.w; u = k.adres(); p.set_title(w.get_title() or ladny(u) or _('Nowa karta')); p.set_loading(w.is_loading() and not u.startswith('mist:')); f = w.get_favicon(); p.set_icon(f if f and u.startswith('http') else None); p.set_indicator_icon(Gio.ThemedIcon.new('audio-volume-high-symbolic') if w.is_playing_audio() else None)
        if k is self.k(): self.odswiez()
    def odswiez(self):
        k = self.k()
        if not k: return False
        w, u = k.w, k.adres(); self.wst.set_sensitive(w.can_go_back()); self.dal.set_sensitive(w.can_go_forward()); lad = w.is_loading() and not u.startswith('mist:'); self.odn.set_icon_name('process-stop-symbolic' if lad else 'view-refresh-symbolic'); self.odn.set_tooltip_text(_('Zatrzymaj') if lad else _('Odśwież'))
        self.pole.set_progress_fraction(w.get_estimated_load_progress() if lad else 0); self.set_title((w.get_title() or 'MistWeb') + ' – MistWeb'); http = u.startswith('http')
        if not self.pole.get_state_flags() & Gtk.StateFlags.FOCUS_WITHIN: self.cicho = True; self.pole.set_text(ladny(u)); self.cicho = False
        bez = u.startswith('https:') and not k.tls; self.pole.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, 'channel-secure-symbolic' if bez else 'dialog-warning-symbolic' if http else 'system-search-symbolic'); self.pole.set_icon_tooltip_text(Gtk.EntryIconPosition.PRIMARY, _('Połączenie szyfrowane') if bez else _('Połączenie nieszyfrowane: nie wpisuj tu haseł') if http else None)
        mam = http and self.app.dane.jest(u); self.gwiazda.set_icon_name('starred-symbolic' if mam else 'non-starred-symbolic'); self.gwiazda.set_sensitive(http); self.tarcza.set_sensitive(http and self.app.ust['reklamy']); self.tarcza.set_opacity(1 if k.reklamy else .45); self.tarcza.set_tooltip_text(_('Reklamy na tej stronie są blokowane') if k.reklamy else _('Reklamy na tej stronie są dozwolone')); self.ai.set_sensitive(http); return False
    # ------------------------------------------------ pasek adresu
    def fokus_pola(self, _f):
        u = self.k().adres() if self.k() else ''; self.cicho = True; self.pole.set_text('' if u.startswith('mist:') else u); self.cicho = False; GLib.idle_add(lambda: self.pole.select_region(0, -1))
    def idz(self, u=None): u = u or D.adres(self.pole.get_text(), self.app.ust['wyszukiwarka']); self.pop.popdown(); self.pole.get_text().strip() and (self.k() or self.karta(None)).w.load_uri(u); self.w() and self.w().grab_focus()
    cicho = False
    def podpowiadaj(self, _e):
        if self.cicho: return
        q = self.pole.get_text().strip(); r = self.app.dane.podpowiedzi(q) if q else []; self.lp.remove_all()
        if not r: self.pop.popdown(); return
        for u, t, zak in r: b = Gtk.Box(spacing=10); b.add_css_class('podpowiedz'); b.append(Gtk.Image(icon_name='starred-symbolic' if zak else 'document-open-recent-symbolic')); b.append(Gtk.Label(label=t or ladny(u), ellipsize=Pango.EllipsizeMode.END, max_width_chars=44, xalign=0)); a = Gtk.Label(label=ladny(u), ellipsize=Pango.EllipsizeMode.END, max_width_chars=40, xalign=0, hexpand=True); a.add_css_class('url'); b.append(a); w = Gtk.ListBoxRow(child=b); w.url = u; self.lp.append(w)
        self.pop.set_size_request(max(300, self.pole.get_width()), -1); self.pop.popup(); self.lp.unselect_all()
    def klawisz_pola(self, _k, kod, _s, _st):
        z = Gdk.keyval_name(kod); w = self.lp.get_selected_row()
        if z == 'Escape': self.pop.popdown(); self.w() and self.w().grab_focus(); return True
        if z in ('Down', 'Up') and self.pop.get_visible(): i = (w.get_index() if w else -1 if z == 'Down' else 0) + (1 if z == 'Down' else -1); n = self.lp.get_row_at_index(i) if i >= 0 else None; self.lp.select_row(n); return True
        if z in ('Return', 'KP_Enter') and w and self.pop.get_visible(): self.idz(w.url); return True
        return False
    def ikona_pola(self, _e, _p):
        k = self.k(); u = k.adres()
        if u.startswith('http'): Adw.AlertDialog(heading=D.host(u), body=_('Połączenie jest szyfrowane. Nikt po drodze nie odczyta tego, co wpisujesz.') if u.startswith('https') and not k.tls else _('Połączenie nie jest szyfrowane. Nie wpisuj tu haseł ani numerów kart.')).present(self)
    def przelacz_reklamy(self):
        k = self.k(); h = D.host(k.adres()); self.app.dane.strona(h, 'reklamy', False if k.reklamy else None, True); k.filtruj(); k.w.reload(); self.odswiez()
    def odswiez_strone(self): w = self.w(); w and (w.stop_loading() if w.is_loading() else w.reload())
    # ------------------------------------------------ zakladki i historia
    def zakladka(self):
        k = self.k(); u = k.adres()
        if not u.startswith('http'): return
        self.app.dane.usun_zakladke(u) if self.app.dane.jest(u) else self.app.dane.dodaj(u, k.w.get_title()); [o.pokaz_zakladki() for o in self.app.get_windows() if isinstance(o, Okno)]; self.odswiez()
    def pokaz_zakladki(self):
        while (c := self.zakl.get_first_child()): self.zakl.remove(c)
        z = self.app.dane.zakladki()
        for u, t in z[:40]: b = Gtk.Button(child=Gtk.Label(label=t, ellipsize=Pango.EllipsizeMode.END, max_width_chars=20), tooltip_text=u); b.add_css_class('flat'); b.connect('clicked', lambda _b, u=u: self.w().load_uri(u)); g = Gtk.GestureClick(button=2); g.connect('released', lambda *_x, u=u: self.karta(u, w_tle=True)); b.add_controller(g); self.zakl.append(b)
        self.przew.set_visible(bool(z) and self.app.ust['pasek-zakladek'])
    def lista(self, tytul, pobierz, usun, dodatki=()):
        """Okienko z lista adresow i wyszukiwarka: historia albo zakladki."""
        d = Adw.Dialog(title=tytul, content_width=640, content_height=620); sz = Gtk.SearchEntry(placeholder_text=_('Szukaj'), margin_start=16, margin_end=16, margin_bottom=8); l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START, margin_start=16, margin_end=16, margin_top=4, margin_bottom=20); l.add_css_class('boxed-list'); l.set_placeholder(Gtk.Label(label=_('Pusto'), margin_top=30, margin_bottom=30, css_classes=['dim-label']))
        def wypelnij(*_x):
            l.remove_all()
            for u, t, op in pobierz(sz.get_text()):
                r = Adw.ActionRow(title=GLib.markup_escape_text(t or ladny(u)), subtitle=GLib.markup_escape_text((op + ' · ' if op else '') + ladny(u)), title_lines=1, subtitle_lines=1, activatable=True); r.add_suffix(ikona('user-trash-symbolic', _('Usuń'), lambda u=u: (usun(u), wypelnij()), valign=Gtk.Align.CENTER)); r.connect('activated', lambda _r, u=u: (d.close(), self.karta(u))); l.append(r)
        sz.connect('search-changed', wypelnij); wypelnij(); w = Adw.ToolbarView(content=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=l)); g = Adw.HeaderBar(); w.add_top_bar(g); w.add_top_bar(sz)
        for n, f in dodatki: b = Gtk.Button(label=n); b.connect('clicked', lambda _b, f=f: f(wypelnij)); g.pack_start(b)
        d.set_child(w); d.set_focus(sz); d.present(self)
    def historia(self): self.lista(_('Historia'), lambda q: [(u, t, time.strftime('%d.%m %H:%M', time.localtime(o))) for u, t, o in self.app.dane.historia(q)], self.app.dane.usun, [(_('Wyczyść…'), lambda po: self.wyczysc(po))])
    def okno_zakladek(self):
        def usun(u): self.app.dane.usun_zakladke(u); self.pokaz_zakladki(); self.odswiez()
        def importuj(po):
            def koniec(d, r):
                try: n = self.app.dane.importuj(d.open_finish(r).load_contents(None)[1].decode('utf-8', 'replace'))
                except GLib.Error: return
                self.pokaz_zakladki(); po(); self.dymki.add_toast(Adw.Toast(title=_('Dodane zakładki: {}').format(n)))
            Wybor(title=_('Wybierz plik HTML z zakładkami')).open(self, None, koniec)
        self.lista(_('Zakładki'), lambda q: [(u, t, '') for u, t in reversed(self.app.dane.zakladki()) if q.lower() in (u + t).lower()], usun, [(_('Importuj…'), importuj)])
    def wyczysc(self, po=None):
        g = Adw.PreferencesGroup(); okres = Adw.ComboRow(title=_('Od kiedy'), model=Gtk.StringList.new([_('Ostatnia godzina'), _('Ostatni dzień'), _('Ostatni tydzień'), _('Od początku')]), selected=3); g.add(okres); w = [Adw.SwitchRow(title=t, subtitle=o, active=a) for t, o, a in ((_('Historia'), '', True), (_('Ciasteczka i dane stron'), _('Wyloguje Cię ze stron'), False), (_('Pamięć podręczna'), _('Kopie obrazów i plików stron'), True))]; [g.add(x) for x in w]
        d = Adw.AlertDialog(heading=_('Wyczyść dane przeglądania'), extra_child=g); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Wyczyść')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE)
        def odp(_d, r):
            if r != 'tak': return
            ile = (3600, 86400, 604800, 0)[okres.get_selected()]; T = WebKit.WebsiteDataTypes; t = T(0)
            if w[0].get_active(): self.app.dane.wyczysc(time.time() - ile if ile else 0)
            if w[1].get_active(): t |= T.COOKIES | T.LOCAL_STORAGE | T.SESSION_STORAGE | T.INDEXEDDB_DATABASES | T.SERVICE_WORKER_REGISTRATIONS | T.DOM_CACHE
            if w[2].get_active(): t |= T.DISK_CACHE | T.MEMORY_CACHE
            if t: self.app.sesja.get_website_data_manager().clear(t, ile * 1_000_000, None, lambda m, x: m.clear_finish(x))
            po and po(); self.dymki.add_toast(Adw.Toast(title=_('Wyczyszczone')))
        d.connect('response', odp); d.present(self)
    # ------------------------------------------------ pobieranie
    def pobranie(self, d):
        """Wiersz w okienku Pobrane; d to WebKit.Download."""
        r = Gtk.Box(spacing=10); r.add_css_class('pobranie'); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True, valign=Gtk.Align.CENTER); n = Gtk.Label(label='…', xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE); o = Gtk.Label(xalign=0, css_classes=['dim-label', 'caption']); p = Gtk.ProgressBar(); [v.append(x) for x in (n, p, o)]; r.append(Gtk.Image(icon_name='text-x-generic-symbolic', pixel_size=22)); r.append(v); stop = ikona('window-close-symbolic', _('Przerwij'), d.cancel, valign=Gtk.Align.CENTER); r.append(stop); self.lista_pob.prepend(r); self.pob.set_visible(True); stan = {'blad': None}
        def nazwa(*_x): x = d.get_destination(); x and n.set_label(os.path.basename(x))
        def postep(*_x): nazwa(); od = d.get_response(); c = od.get_content_length() if od else 0; p.set_fraction(d.get_estimated_progress()) if c else p.pulse(); o.set_label(GLib.format_size(d.get_received_data_length()) + (' / ' + GLib.format_size(c) if c else ''))
        def zle(_d, b): stan['blad'] = b.message
        def koniec(_d):
            if d in self.app.pobierane: self.app.pobierane.remove(d)
            nazwa(); p.set_visible(False); stop.set_visible(False); x = d.get_destination()
            if stan['blad'] or not x: o.set_label(_('Przerwane') if 'cancel' in (stan['blad'] or 'cancel').lower() else stan['blad']); return
            o.set_label(GLib.format_size(d.get_received_data_length())); f = Gio.File.new_for_path(x); skad = d.get_request().get_uri() if d.get_request() else ''
            if skad.startswith('http') and not self.prywatne: f.set_attribute_string('metadata::download-uri', skad.split('?')[0], 0, None) if f.query_exists(None) else None   # Wlasciwosci: Pobrano z
            r.append(ikona('document-open-symbolic', _('Otwórz'), lambda: Gtk.FileLauncher(file=f).launch(self), valign=Gtk.Align.CENTER)); r.append(ikona('folder-symbolic', _('Pokaż w folderze'), lambda: Gtk.FileLauncher(file=f).open_containing_folder(self), valign=Gtk.Align.CENTER)); t = Adw.Toast(title=_('Pobrano: {}').format(os.path.basename(x)), button_label=_('Otwórz')); t.connect('button-clicked', lambda _t: Gtk.FileLauncher(file=f).launch(self)); self.dymki.add_toast(t)
        d.connect('notify::destination', nazwa); d.connect('received-data', postep); d.connect('failed', zle); d.connect('finished', koniec); self.app.pobierane.append(d)
    # ------------------------------------------------ inne
    def pytaj_program(self, u):
        a = Gio.AppInfo.get_default_for_uri_scheme(u.split(':', 1)[0])
        if not a: self.dymki.add_toast(Adw.Toast(title=_('Żaden program nie otwiera takich linków'))); return
        d = Adw.AlertDialog(heading=_('Otworzyć {}?').format(a.get_name()), body=_('Strona {} chce otworzyć ten program.').format(D.host(self.k().adres()))); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Otwórz')); d.connect('response', lambda _d, r: r == 'tak' and a.launch_uris([u], None)); d.present(self)
    def stresc(self):
        def gotowe(w, r):
            try: t = w.evaluate_javascript_finish(r).to_string().strip()
            except GLib.Error: return
            t and zapytaj_ai(_('Streść tę stronę w kilku punktach.') + '\n\n' + (w.get_title() or '') + '\n' + t[:9000])
        self.w().evaluate_javascript("(document.querySelector('article, main') || document.body).innerText", -1, 'MistWeb', None, None, gotowe)
    def znajdz(self):
        w, t = self.w(), self.sz.get_text(); f = w.get_find_controller()
        if not getattr(w, 'liczy', False): w.liczy = True; f.connect('found-text', lambda _f, n: self.sz_ile.set_label(_('Znaleziono: {}').format(n if n < 1000 else '1000+'))); f.connect('failed-to-find-text', lambda _f: self.sz_ile.set_label(_('Brak') if self.sz.get_text() else ''))
        f.search(t, WebKit.FindOptions.CASE_INSENSITIVE | WebKit.FindOptions.WRAP_AROUND, 1000) if t else f.search_finish()
    def pelny(self, tak): self.pelnoekran = tak; self.rama.set_reveal_top_bars(not tak); self.fullscreen() if tak else self.unfullscreen()
    def zoom(self, k):
        w = self.w(); z = 1.0 if k == 0 else round(max(.3, min(4, w.get_zoom_level() + k * .1)), 2); w.set_zoom_level(z); h = D.host(self.k().adres()); h and not self.prywatne and self.app.dane.strona(h, 'zoom', None if z == 1 else z, True); self.dymki.dismiss_all(); self.dymki.add_toast(Adw.Toast(title=f'{round(z * 100)}%', timeout=1))
    def zrob_menu(self):
        m = Gio.Menu()
        for grupa in (((_('Nowa karta'), 'nowa'), (_('Nowe okno'), 'okno'), (_('Nowe okno prywatne'), 'prywatne'), (_('Przywróć zamkniętą kartę'), 'przywroc')), ((_('Zakładki'), 'zakladki'), (_('Historia'), 'historia'), (_('Wyczyść dane przeglądania…'), 'wyczysc')), ((_('Powiększ'), 'zoom-plus'), (_('Pomniejsz'), 'zoom-minus'), (_('Zwykły rozmiar'), 'zoom-zero')), ((_('Znajdź na stronie…'), 'znajdz'), (_('Drukuj…'), 'drukuj'), (_('Pełny ekran'), 'pelny')), ((_('Ustawienia'), 'ustawienia'),)):
            s = Gio.Menu(); [s.append(n, 'win.' + a) for n, a in grupa]; m.append_section(None, s)
        return m
    def skroty(self):
        v = self.karty
        def wybrana(i): n = v.get_n_pages(); n and v.set_selected_page(v.get_nth_page(n - 1 if i == 9 else min(i, n) - 1))
        def inne(): p = v.get_selected_page(); v.close_other_pages(p)
        A = {'nowa': (lambda: self.karta(fokus=True), '<Control>t'), 'okno': (lambda: self.nowe().karta(), '<Control>n'), 'prywatne': (lambda: self.nowe(True).karta(), '<Control><Shift>n', '<Control><Shift>p'), 'przywroc': (lambda: self.zamkniete and self.karta(self.zamkniete.pop()), '<Control><Shift>t'), 'zamknij': (lambda: self.k() and self.zamknij(self.k()), '<Control>w', '<Control>F4'), 'zamknij-inne': (inne,), 'powiel': (lambda: self.karta(self.k().adres(), po=self.k()),),
             'zakladki': (self.okno_zakladek, '<Control><Shift>o'), 'gwiazdka': (self.zakladka, '<Control>d'), 'historia': (self.historia, '<Control>h'), 'wyczysc': (self.wyczysc, '<Control><Shift>Delete'), 'adres': (lambda: self.pole.grab_focus(), '<Control>l', '<Alt>d', 'F6'), 'odswiez': (lambda: self.w().reload(), '<Control>r', 'F5'), 'odswiez-calkiem': (lambda: self.w().reload_bypass_cache(), '<Control><Shift>r', '<Control>F5'), 'wstecz': (lambda: self.w().go_back(), '<Alt>Left'), 'dalej': (lambda: self.w().go_forward(), '<Alt>Right'), 'start': (lambda: self.w().load_uri('mist:start'), '<Alt>Home'),
             'zoom-plus': (lambda: self.zoom(1), '<Control>plus', '<Control>equal', '<Control>KP_Add'), 'zoom-minus': (lambda: self.zoom(-1), '<Control>minus', '<Control>KP_Subtract'), 'zoom-zero': (lambda: self.zoom(0), '<Control>0', '<Control>KP_0'), 'znajdz': (lambda: (self.szukajka.set_search_mode(True), self.sz.grab_focus()), '<Control>f'), 'drukuj': (lambda: WebKit.PrintOperation.new(self.w()).run_dialog(self), '<Control>p'), 'pelny': (lambda: self.unfullscreen() if self.is_fullscreen() else self.fullscreen(), 'F11'), 'narzedzia': (lambda: self.w().get_inspector().show(), 'F12', '<Control><Shift>i'), 'ustawienia': (self.ustawienia, '<Control>comma')}
        for i in range(1, 10): A[f'karta{i}'] = (lambda i=i: wybrana(i), f'<Control>{i}', f'<Alt>{i}')
        for n, (f, *sk) in A.items(): a = Gio.SimpleAction.new(n, None); a.connect('activate', lambda _a, _p, f=f: self.w() is not None and f()); self.add_action(a); sk and self.app.set_accels_for_action('win.' + n, sk)
        for d, b in ((8, lambda: self.w().go_back()), (9, lambda: self.w().go_forward())): g = Gtk.GestureClick(button=d, propagation_phase=Gtk.PropagationPhase.CAPTURE); g.connect('pressed', lambda *_x, b=b: self.w() and b()); self.add_controller(g)
    def ustawienia(self):
        u = self.app.ust; d = Adw.PreferencesDialog(title=_('Ustawienia'), content_width=620, content_height=640); s = Adw.PreferencesPage(); d.add(s)
        def grupa(t, *w, opis=''): g = Adw.PreferencesGroup(title=t, description=opis or None); [g.add(x) for x in w if x]; s.add(g)
        def prz(t, o, k, po=None): r = Adw.SwitchRow(title=t, subtitle=o, active=u[k]); r.connect('notify::active', lambda r, _p: (u.zapisz(**{k: r.get_active()}), po and po())); return r
        kl = list(D.WYSZUKIWARKI); r = Adw.ComboRow(title=_('Wyszukiwarka'), model=Gtk.StringList.new([D.WYSZUKIWARKI[k][0] for k in kl]), selected=kl.index(u['wyszukiwarka']) if u['wyszukiwarka'] in kl else 0); r.connect('notify::selected', lambda r, _p: u.zapisz(wyszukiwarka=kl[r.get_selected()]))
        dom = Adw.ActionRow(title=_('Przeglądarka domyślna'), subtitle=_('Linki z innych programów otwierają się w MistWeb') if czy_domyslna() else _('Linki otwiera teraz inna przeglądarka'))
        if not czy_domyslna(): b = Gtk.Button(label=_('Ustaw MistWeb'), valign=Gtk.Align.CENTER); b.connect('clicked', lambda b: (ustaw_domyslna(), b.set_visible(False), dom.set_subtitle(_('Linki z innych programów otwierają się w MistWeb')))); dom.add_suffix(b)
        okna = lambda: [o for o in self.app.get_windows() if isinstance(o, Okno)]; grupa(_('Ogólne'), dom, r, prz(_('Przywracaj karty z ostatniego razu'), '', 'przywracaj'), prz(_('Pasek zakładek'), _('Pod paskiem adresu'), 'pasek-zakladek', lambda: [o.pokaz_zakladki() for o in okna()]))
        def filtry(): [o.karty.get_nth_page(i).get_child().filtruj() for o in okna() for i in range(o.karty.get_n_pages())]; self.odswiez()
        grupa(_('Prywatność'), prz(_('Blokuj reklamy i śledzenie'), _('Dla jednej strony wyłączysz je tarczą obok adresu'), 'reklamy', filtry), prz(_('Ograniczaj śledzenie między stronami'), _('Usuwa ciasteczka firm, które Cię śledzą'), 'sledzenie', lambda: self.app.sesja.set_itp_enabled(u['sledzenie'])))
        kat = Adw.ActionRow(title=_('Folder na pobrane pliki'), subtitle=GLib.markup_escape_text(self.app.folder())); b = Gtk.Button(label=_('Zmień…'), valign=Gtk.Align.CENTER); kat.add_suffix(b)
        def wybrano(x, r):
            try: p = x.select_folder_finish(r).get_path()
            except GLib.Error: return
            u.zapisz(pobrane=p); kat.set_subtitle(GLib.markup_escape_text(p))
        b.connect('clicked', lambda _b: Wybor().select_folder(self, None, wybrano)); grupa(_('Pobieranie'), kat, prz(_('Zawsze pytaj, gdzie zapisać'), '', 'pytaj-gdzie')); w = Adw.ActionRow(title='MistWeb', subtitle=f'WebKitGTK {WebKit.get_major_version()}.{WebKit.get_minor_version()}.{WebKit.get_micro_version()}'); grupa(_('O przeglądarce'), w, opis=_('Filmy zabezpieczone DRM (na przykład Netflix) wymagają innej przeglądarki, na przykład Firefoksa z MistStore.')); d.present(self)

def czy_domyslna(): a = Gio.AppInfo.get_default_for_uri_scheme('https'); return bool(a) and a.get_id() == 'mistos-web.desktop'
def ustaw_domyslna():
    a = Gio.DesktopAppInfo.new('mistos-web.desktop')
    if a: [a.set_as_default_for_type(t) for t in ('x-scheme-handler/https', 'x-scheme-handler/http', 'text/html', 'application/xhtml+xml')]

class MistWeb(Adw.Application):
    def __init__(self): super().__init__(application_id='pl.mistos.web', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE); self.gotowa = False; self.pobierane = []; self.filtry = []
    def przygotuj(self):
        self.gotowa = True; styl.zaloz(self, STYL); self.ust = D.Ustawienia(); self.dane = D.Baza(); self.kontekst = WebKit.WebContext(); self.kontekst.set_cache_model(WebKit.CacheModel.WEB_BROWSER); self.kontekst.register_uri_scheme('mist', self.wlasna); j = [x.replace('_', '-') for x in GLib.get_language_names() if '.' not in x and '@' not in x and x != 'C']; j and self.kontekst.set_preferred_languages(j)
        o = self.opcje = WebKit.Settings(); [o.set_property(k, v) for k, v in {'enable-developer-extras': True, 'enable-smooth-scrolling': not BEZ_KARTY, 'enable-webrtc': True, 'enable-media-stream': True, 'enable-back-forward-navigation-gestures': True, 'javascript-can-open-windows-automatically': True, 'enable-encrypted-media': False, 'enable-html5-local-storage': True}.items()]
        if BEZ_KARTY: o.set_property('hardware-acceleration-policy', WebKit.HardwareAccelerationPolicy.NEVER)
        self.sesja = WebKit.NetworkSession.new(os.path.join(D.KAT, 'strony'), os.path.join(D.PAMIEC, 'strony')); c = self.sesja.get_cookie_manager(); c.set_persistent_storage(os.path.join(D.KAT, 'ciasteczka.db'), WebKit.CookiePersistentStorage.SQLITE); self.ustaw_sesje(self.sesja); os.makedirs(D.PAMIEC, exist_ok=True); self.magazyn = WebKit.UserContentFilterStore.new(os.path.join(D.PAMIEC, 'filtry')); self.wczytaj_filtry()
    def ustaw_sesje(self, s): s.set_itp_enabled(self.ust['sledzenie']); s.get_website_data_manager().set_favicons_enabled(True); s.connect('download-started', self.pobieranie)
    def prywatna(self): s = WebKit.NetworkSession.new_ephemeral(); self.ustaw_sesje(s); return s
    # ------------------------------------------------ strony mist:
    def wlasna(self, z):
        w = z.get_web_view(); u = z.get_uri(); p = z.get_path() or u[5:]; odrzuc = lambda: z.finish_error(GLib.Error.new_literal(Gio.io_error_quark(), 'mist', Gio.IOErrorEnum.NOT_FOUND))
        if w is None: odrzuc(); return
        if p == 'start': o = w.get_root(); b = S.start([(a, t) for a, t in ([] if getattr(o, 'prywatne', False) else self.kafle())], getattr(o, 'prywatne', False)).encode(); z.finish(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(b)), len(b), 'text/html')
        elif p.startswith('ikona') and (w.get_uri() or '').startswith('mist:'):
            a = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query).get('u', [''])[0]
            def jest(db, r):
                try: b = db.get_favicon_finish(r).save_to_png_bytes(); z.finish(Gio.MemoryInputStream.new_from_bytes(b), b.get_size(), 'image/png')
                except GLib.Error: odrzuc()
            db = self.sesja.get_website_data_manager().get_favicon_database(); db.get_favicon(a, None, jest) if db else odrzuc()
        else: odrzuc()
    def kafle(self): z = [(u, t) for u, t in self.dane.zakladki()][:8]; m = {D.host(u) for u, _t in z}; return (z + [(u, t) for u, t in self.dane.czeste(12) if D.host(u) not in m])[:12]
    # ------------------------------------------------ filtry reklam
    def wczytaj_filtry(self):
        import json
        def gotowy(s, r, zapis):
            try: f = (s.save_finish if zapis else s.load_finish)(r)
            except GLib.Error as e: print('filtr:', e.message, file=sys.stderr); return
            self.filtry = [x for x in self.filtry if x.get_identifier() != f.get_identifier()] + [f]
            for o in self.get_windows():
                if isinstance(o, Okno): [o.karty.get_nth_page(i).get_child().filtruj() for i in range(o.karty.get_n_pages())]
        self.magazyn.save('wbudowane', GLib.Bytes.new(json.dumps(D.wbudowane()).encode()), None, lambda s, r: gotowy(s, r, True)); znak = os.path.join(D.PAMIEC, 'listy.czas')
        try: wiek = time.time() - os.path.getmtime(znak)
        except OSError: wiek = 1e9
        if wiek < 1e9: self.magazyn.load('listy', None, lambda s, r: gotowy(s, r, False))
        if wiek < 5 * 86400 or not self.ust['reklamy']: return
        def praca():
            import ikony_flathub
            t = []
            for a in D.LISTY:
                try: t.append(ikony_flathub.otworz(a, czas=40).read(20_000_000).decode('utf-8', 'replace'))
                except (OSError, ValueError): pass
            if not t: return
            b = json.dumps(D.przetlumacz('\n'.join(t))).encode()
            def zapisz(): self.magazyn.save('listy', GLib.Bytes.new(b), None, lambda s, r: gotowy(s, r, True)); open(znak, 'w').close(); return False
            GLib.idle_add(zapisz)
        GLib.timeout_add_seconds(8, lambda: threading.Thread(target=praca, daemon=True).start() and False)
    # ------------------------------------------------ pobieranie
    def folder(self): return self.ust['pobrane'] if os.path.isdir(self.ust['pobrane']) else GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or GLib.get_home_dir()
    def pobieranie(self, _s, d):
        w = d.get_web_view(); o = w.get_root() if w else None; o = o if isinstance(o, Okno) else next((x for x in self.get_windows() if isinstance(x, Okno)), None); d.set_allow_overwrite(True)
        def gdzie(_d, nazwa):
            nazwa = re.sub(r'[/\x00-\x1f]', '_', os.path.basename(nazwa or '')).lstrip('.') or 'plik'
            if self.ust['pytaj-gdzie'] and o:
                def wybrano(x, r):
                    try: d.set_destination(x.save_finish(r).get_path())
                    except GLib.Error: d.cancel()
                Wybor(initial_name=nazwa, initial_folder=Gio.File.new_for_path(self.folder())).save(o, None, wybrano); return True
            p = os.path.join(self.folder(), nazwa); b, e = os.path.splitext(p); i = 1
            while os.path.exists(p): p = f'{b} ({i}){e}'; i += 1
            d.set_destination(p); return False
        d.connect('decide-destination', gdzie); o and o.pobranie(d)
    # ------------------------------------------------ start
    def do_command_line(self, cl):
        if not self.gotowa: self.przygotuj()
        a = cl.get_arguments()[1:]; pryw = '--prywatne' in a; adr = [D.adres(x if '://' in x or not os.path.exists(p := os.path.join(cl.get_cwd() or '/', x)) else GLib.filename_to_uri(os.path.abspath(p)), self.ust['wyszukiwarka']) for x in a if not x.startswith('--')]
        o = next((x for x in self.get_windows() if isinstance(x, Okno) and x.prywatne == pryw), None) if adr else None; nowe = o is None
        if nowe: o = Okno(self, pryw)
        if nowe and not adr and not pryw and self.ust['przywracaj'] and self.ust['karty'] and len(self.get_windows()) == 1: adr = [u for u in self.ust['karty'] if isinstance(u, str) and u.startswith('http')]
        for u in adr or ['mist:start']: o.karta(u)
        o.present(); return 0
if __name__ == '__main__': sys.exit(MistWeb().run(sys.argv))
