// Menu Start MistOS: przycisk i wyszukiwarka na pasku, przypiete programy, wyniki na zywo, wylaczanie.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import AccountsService from 'gi://AccountsService';
import {AppMenu} from 'resource:///org/gnome/shell/ui/appMenu.js';
import * as AppFavorites from 'resource:///org/gnome/shell/ui/appFavorites.js';
import * as BoxPointer from 'resource:///org/gnome/shell/ui/boxpointer.js';
import {dodatkiMenu} from './pasek.js';
import {litera} from './nakl_wspolne.js';
import {ruch, BEZ3D, uruchom} from './ruch.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import * as SystemActions from 'resource:///org/gnome/shell/misc/systemActions.js';
import {Avatar} from 'resource:///org/gnome/shell/ui/userWidget.js';

const {EASE_OUT_QUAD, EASE_OUT_CUBIC} = Clutter.AnimationMode;
const PION = Clutter.Orientation.VERTICAL;
const ROZMIARY = {maly: [4, 450, 570], sredni: [6, 640, 684], duzy: [8, 850, 796]}, WIERSZY = wys => Math.max(2, Math.floor((wys - 226) / 112));   // kolumny, szerokosc, wysokosc

// Napisy: [szukaj, podpowiedz, przypiete, wszystkie, wroc, w internecie, brak wynikow, wyloguj, uruchom ponownie, wylacz, ustawienia, pliki]
const TEKSTY = {
    en: 'Search|Search apps, files and settings|Pinned|All apps|Back|Search the web|No results|Log out|Restart|Power off|Settings|Files|Ask MistAI',
    pl: 'Szukaj|Szukaj programów, plików i ustawień|Przypięte|Wszystkie programy|Wróć|Szukaj w internecie|Brak wyników|Wyloguj|Uruchom ponownie|Wyłącz|Ustawienia|Pliki|Zapytaj MistAI',
    uk: 'Пошук|Пошук програм, файлів і налаштувань|Закріплені|Усі програми|Назад|Шукати в інтернеті|Нічого не знайдено|Вийти|Перезапустити|Вимкнути|Налаштування|Файли|Запитати MistAI',
    de: 'Suchen|Programme, Dateien und Einstellungen suchen|Angeheftet|Alle Programme|Zurück|Im Internet suchen|Keine Ergebnisse|Abmelden|Neu starten|Ausschalten|Einstellungen|Dateien|MistAI fragen',
    fr: 'Rechercher|Rechercher des applications, fichiers et paramètres|Épinglées|Toutes les applications|Retour|Rechercher sur Internet|Aucun résultat|Se déconnecter|Redémarrer|Éteindre|Paramètres|Fichiers|Demander à MistAI',
    it: 'Cerca|Cerca app, file e impostazioni|Bloccate|Tutte le app|Indietro|Cerca sul web|Nessun risultato|Esci|Riavvia|Spegni|Impostazioni|File|Chiedi a MistAI',
    be: 'Пошук|Пошук праграм, файлаў і налад|Замацаваныя|Усе праграмы|Назад|Шукаць у інтэрнэце|Нічога не знойдзена|Выйсці|Перазапусціць|Выключыць|Налады|Файлы|Спытаць MistAI',
    ru: 'Поиск|Поиск программ, файлов и параметров|Закреплённые|Все программы|Назад|Искать в интернете|Ничего не найдено|Выйти|Перезагрузить|Выключить|Параметры|Файлы|Спросить MistAI',
    zh_TW: '搜尋|搜尋應用程式、檔案與設定|已釘選|所有應用程式|返回|搜尋網路|沒有結果|登出|重新啟動|關機|設定|檔案|詢問 MistAI',
    zh_CN: '搜索|搜索应用、文件和设置|已固定|所有应用|返回|搜索网页|无结果|注销|重启|关机|设置|文件|询问 MistAI',
    es: 'Buscar|Buscar aplicaciones, archivos y ajustes|Ancladas|Todas las aplicaciones|Atrás|Buscar en la web|Sin resultados|Cerrar sesión|Reiniciar|Apagar|Configuración|Archivos|Preguntar a MistAI',
    pt: 'Procurar|Procurar aplicações, ficheiros e definições|Afixadas|Todas as aplicações|Voltar|Procurar na Web|Sem resultados|Terminar sessão|Reiniciar|Desligar|Definições|Ficheiros|Perguntar ao MistAI',
    cs: 'Hledat|Hledat aplikace, soubory a nastavení|Připnuté|Všechny aplikace|Zpět|Hledat na webu|Žádné výsledky|Odhlásit se|Restartovat|Vypnout|Nastavení|Soubory|Zeptat se MistAI',
    sk: 'Hľadať|Hľadať aplikácie, súbory a nastavenia|Pripnuté|Všetky aplikácie|Späť|Hľadať na webe|Žiadne výsledky|Odhlásiť sa|Reštartovať|Vypnúť|Nastavenia|Súbory|Opýtať sa MistAI',
    sl: 'Iskanje|Iskanje programov, datotek in nastavitev|Pripeto|Vsi programi|Nazaj|Išči v spletu|Ni zadetkov|Odjava|Ponovni zagon|Izklop|Nastavitve|Datoteke|Vprašaj MistAI',
};
// Menu systemu: [zainstalowane aplikacje, zasilanie, system, urzadzenia, siec, dyski, menedzer zadan, uruchom, zamknij lub wyloguj, zablokuj, uspij, pulpit, najczesciej uzywane, w ustawieniach]
const SYSTEM = {
    en: 'Installed apps|Power options|System|Device manager|Network connections|Disk management|Task manager|Run|Shut down or sign out|Lock|Sleep|Desktop|Most used|Quick access',
    pl: 'Zainstalowane aplikacje|Opcje zasilania|System|Menedżer urządzeń|Połączenia sieciowe|Zarządzanie dyskami|Menedżer zadań|Uruchom|Zamknij lub wyloguj się|Zablokuj|Uśpij|Pulpit|Najczęściej używane|Szybki dostęp',
    de: 'Installierte Apps|Energieoptionen|System|Geräte-Manager|Netzwerkverbindungen|Datenträgerverwaltung|Task-Manager|Ausführen|Herunterfahren oder abmelden|Sperren|Bereitschaft|Desktop|Meistverwendet|Schnellzugriff',
    fr: 'Applications installées|Options d’alimentation|Système|Gestionnaire de périphériques|Connexions réseau|Gestion des disques|Gestionnaire des tâches|Exécuter|Arrêter ou se déconnecter|Verrouiller|Mettre en veille|Bureau|Les plus utilisées|Accès rapide',
    es: 'Aplicaciones instaladas|Opciones de energía|Sistema|Administrador de dispositivos|Conexiones de red|Administración de discos|Administrador de tareas|Ejecutar|Apagar o cerrar sesión|Bloquear|Suspender|Escritorio|Más usadas|Acceso rápido',
    it: 'App installate|Opzioni risparmio energia|Sistema|Gestione dispositivi|Connessioni di rete|Gestione disco|Gestione attività|Esegui|Arresta o disconnetti|Blocca|Sospendi|Desktop|Più usate|Accesso rapido',
    uk: 'Установлені програми|Електроживлення|Система|Диспетчер пристроїв|Мережні підключення|Керування дисками|Диспетчер завдань|Виконати|Вимкнути або вийти|Заблокувати|Сон|Робочий стіл|Найчастіше вживані|Швидкий доступ',
    cs: 'Nainstalované aplikace|Možnosti napájení|Systém|Správce zařízení|Síťová připojení|Správa disků|Správce úloh|Spustit|Vypnout nebo odhlásit|Zamknout|Uspat|Plocha|Nejpoužívanější|Rychlý přístup',
};
// pokazuje pulpit, a drugi raz przywraca te same okna
let schowane = [];
function pokazPulpit() {
    const okna = global.workspace_manager.get_active_workspace().list_windows().filter(o => !o.minimized && !o.skip_taskbar);
    if (okna.length) { schowane = okna; okna.forEach(o => o.minimize()); } else { schowane.filter(o => o.get_compositor_private()).forEach(o => o.unminimize()); schowane = []; }
}
const jezyki = GLib.get_language_names().map(n => n.split('.')[0]);
const kod = jezyki.map(n => TEKSTY[n] ? n : n.split('_')[0]).find(n => TEKSTY[n]) ?? 'en';
const [T_SZUKAJ, T_PODP, T_PRZYPIETE, T_WSZYSTKIE, T_WROC, T_SIEC, T_BRAK, T_WYLOGUJ, T_RESTART, T_WYLACZ, T_USTAWIENIA, T_PLIKI, T_AI] = TEKSTY[kod].split('|');

// MistAI jest pomocnikiem dopiero wtedy, gdy uzytkownik pobral model
export function mistaiGotowy() {
    try {
        const lista = Gio.File.new_for_path(GLib.build_filenamev([GLib.get_user_data_dir(), 'mistos', 'ai'])).enumerate_children('standard::name', Gio.FileQueryInfoFlags.NONE, null);
        for (let i = lista.next_file(null); i; i = lista.next_file(null))
            if (i.get_name().endsWith('.gguf')) return true;
    } catch { /* brak katalogu */ }
    return false;
}
export function zapytajAI(...arg) {
    const l = new Gio.SubprocessLauncher({flags: Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE});
    l.set_environ(global.create_app_launch_context(0, -1).get_environment());
    l.spawnv(['mistos-ai', ...arg]);
}

const programy = () => Shell.AppSystem.get_default().get_installed()
    .filter(i => { try { return i.should_show(); } catch { return false; } })
    .map(i => Shell.AppSystem.get_default().lookup_app(i.get_id())).filter(a => a);
const zwykly = t => t.toLocaleLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replaceAll('ł', 'l');

function wskok(aktor, i) {
    if (!ruch() || BEZ3D) return;
    aktor.opacity = 0; aktor.ease({opacity: 255, delay: Math.min(i * 8, 90), duration: 140, mode: EASE_OUT_QUAD});
}

const Kafel = GObject.registerClass(class MistKafel extends St.Button {
    _init(start, app, szer = 88) {
        super._init({style_class: 'mist-kafel', can_focus: true, button_mask: St.ButtonMask.ONE | St.ButtonMask.THREE, accessible_name: app.get_name()});
        this.app = app;
        // podswietlenie obejmuje tylko ikone i nazwe, tak jak na pulpicie, a nie cala kratke siatki
        const v = new St.BoxLayout({orientation: PION, x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.START, y_expand: true, style_class: 'mist-kafel-pole'});
        const ikona = app.create_icon_texture(44); ikona.x_align = Clutter.ActorAlign.CENTER;
        v.add_child(ikona);
        const l = new St.Label({text: app.get_name(), style_class: 'mist-kafel-nazwa', x_align: Clutter.ActorAlign.CENTER});
        l.clutter_text.set({line_wrap: true, line_wrap_mode: 0, ellipsize: 3, line_alignment: 1});
        v.add_child(l);
        this.set_child(v); this.set_style(`width: ${szer}px;`); l.set_style(`max-width: ${szer - 12}px;`);
        // dluga nazwa zajmuje dwa wiersze; bez podanej wysokosci Pango skraca ja do jednego
        l.connect('notify::mapped', () => { if (!l.mapped || l._dwa) return; const [sz, wy] = l.clutter_text.create_pango_layout(app.get_name()).get_pixel_size(), sk = St.ThemeContext.get_for_stage(global.stage).scale_factor; l._dwa = true; if (sz > (szer - 12) * sk) l.set_style(`max-width: ${szer - 12}px; height: ${Math.ceil(wy * 2 / sk)}px;`); });
        this.connect('clicked', (_b, ktory) => ktory === 3 ? start.menuProgramu(this) : start.uruchom(app));
        this.connect('popup-menu', () => start.menuProgramu(this));
    }
});

class Wiersz {
    constructor(start, ikona, tytul, opis, akcja) {
        this.akcja = akcja;
        this.actor = new St.Button({style_class: 'mist-wiersz', can_focus: true, x_expand: true, accessible_name: tytul});
        const h = new St.BoxLayout({x_expand: true});
        h.add_child(ikona);
        const v = new St.BoxLayout({orientation: PION, y_align: Clutter.ActorAlign.CENTER, x_expand: true});
        for (const [t, k] of [[tytul, 'mist-wiersz-tytul'], [opis, 'mist-wiersz-opis']]) {
            if (!t) continue;
            const l = new St.Label({text: t, style_class: k});
            l.clutter_text.ellipsize = 3;
            v.add_child(l);
        }
        h.add_child(v);
        this.actor.set_child(h);
        this.actor.connect('clicked', () => { start.menu.close(BoxPointer.PopupAnimation.FULL); akcja(); });
    }
}

export class Start {
    constructor(ustawienia) {
        this._ust = ustawienia;
        this._anuluj = new Gio.Cancellable();
        this._zrodlo = new St.Widget({width: 1, height: 1, opacity: 0});
        Main.layoutManager.uiGroup.add_child(this._zrodlo);
        this.menu = new PopupMenu.PopupMenu(this._zrodlo, 0.5, St.Side.BOTTOM);
        this.menu.actor.add_style_class_name('mist-start');
        this.menu.actor.hide();
        Main.uiGroup.add_child(this.menu.actor);
        this._menadzer = new PopupMenu.PopupMenuManager(this._zrodlo);
        this._menadzer.addMenu(this.menu);
        this._podmenu = new PopupMenu.PopupMenuManager(this._zrodlo);
        this._buduj();
        this.menu.connect('open-state-changed', (_m, otwarte) => {
            this._przyciski().forEach(b => b[otwarte ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'));
            if (!otwarte)
                this._anuluj.cancel();
        });

        // Klawisz Windows otwiera Start (przeglad okien zostaje pod Aktywnosciami i Super+S)
        this._stary = GObject.signal_handler_find(global.display, {signalId: 'overlay-key'});
        if (this._stary)
            GObject.signal_handler_block(global.display, this._stary);
        this._klawisz = global.display.connect('overlay-key', () => {
            if (Main.overview.visible) Main.overview.hide(); else this.przelacz();
        });
        Main.wm.allowKeybinding('overlay-key', Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW | Shell.ActionMode.POPUP);
        this._paski = new Map();
        this.szukajka = new Szukajka(this);
        if (this._ust)
            Main.wm.addKeybinding('menu-systemu', this._ust, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW, () => { const p = [...this._paski.values()].find(x => x.mapped); if (p) this.menuSystemu(p._start); });
    }

    zniszcz() {
        this._koniec = true;
        if (this._ust) Main.wm.removeKeybinding('menu-systemu');
        this.szukajka.zniszcz();
        this._system?.destroy();
        this._anuluj.cancel();
        if (this._stary)
            GObject.signal_handler_unblock(global.display, this._stary);
        global.display.disconnect(this._klawisz);
        Main.wm.allowKeybinding('overlay-key', Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW);
        for (const p of [...this._paski.values()]) p.destroy();
        this._paski.clear();
        if (this._czas) GLib.source_remove(this._czas);
        this.menu.destroy();
        this._zrodlo.destroy();
    }

    // ------------------------------------------------------------ przyciski na pasku
    _przyciski() { return [...this._paski.values()].map(p => p._start); }

    naJasnym(jasny) {
        this._jasny = jasny;
        for (const p of this._paski.values()) p[jasny ? 'add_style_class_name' : 'remove_style_class_name']('na-jasnym');
    }

    dodajDoDoku(dok) {
        // wewnatrz przewijanej listy, zeby "na srodku" obejmowalo tez Start i wyszukiwarke
        const dash = dok.dash, gdzie = dash?._box?.get_parent() ?? dash?._dashContainer;
        if (!gdzie || this._paski.has(dok)) return;
        const pion = gdzie.orientation === PION;
        const pudlo = new St.BoxLayout({orientation: pion ? PION : Clutter.Orientation.HORIZONTAL, style_class: 'mist-pasek', y_align: Clutter.ActorAlign.CENTER, x_align: Clutter.ActorAlign.CENTER});
        if (this._jasny) pudlo.add_style_class_name('na-jasnym');
        const start = pudlo._start = new St.Button({style_class: 'mist-start-przycisk', can_focus: true, accessible_name: 'Start', y_align: Clutter.ActorAlign.CENTER});
        const ikona = new St.Icon({icon_name: 'mistos', icon_size: dash.iconSize});
        start.set_child(ikona);
        start.button_mask = St.ButtonMask.ONE; start.connect('clicked', () => this.przelacz(pudlo));
        start.connect('button-press-event', (_a, z) => { if (z.get_button() !== Clutter.BUTTON_SECONDARY) return Clutter.EVENT_PROPAGATE; this.menuSystemu(start); return Clutter.EVENT_STOP; });   // od razu przy nacisnieciu
        GLib.timeout_add(GLib.PRIORITY_LOW, 2500, () => { if (!this._koniec && !this._system && start.mapped) { const m = Main.layoutManager.findMonitorForActor(start), [, py] = start.get_transformed_position(); if (m) this._budujSystem(start, py < m.y + m.height / 2); } return GLib.SOURCE_REMOVE; });
        start.connect('popup-menu', () => this.menuSystemu(start));
        pudlo.add_child(start);
        const szukaj = new St.Button({style_class: 'mist-szukaj', can_focus: true, accessible_name: T_SZUKAJ, y_align: Clutter.ActorAlign.CENTER});
        const h = new St.BoxLayout();
        h.add_child(new St.Icon({icon_name: 'system-search-symbolic', icon_size: 18, y_align: Clutter.ActorAlign.CENTER}));
        const napis = new St.Label({text: T_SZUKAJ, y_align: Clutter.ActorAlign.CENTER, x_expand: true});
        h.add_child(napis);
        szukaj.set_child(h);
        pudlo._szukaj = szukaj;
        szukaj.connect('clicked', () => this.szukajka.przelacz(pudlo));
        pudlo.add_child(szukaj);
        const wyglad = () => {
            const tryb = this._ust?.get_string('szukaj') ?? 'pole';
            szukaj.visible = tryb !== 'ukryte';
            napis.visible = tryb === 'pole' && !pion;
            szukaj[napis.visible ? 'remove_style_class_name' : 'add_style_class_name']('sama-ikona');
            ikona.icon_size = dash.iconSize;
        };
        wyglad();
        const u = this._ust?.connect('changed::szukaj', wyglad), r = dash.connect('icon-size-changed', wyglad);
        pudlo.connect('destroy', () => {
            if (u) this._ust.disconnect(u);
            try { dash.disconnect(r); } catch { /* dok juz zniknal */ }
            this._paski.delete(dok);
        });
        gdzie.insert_child_at_index(pudlo, 0);
        this._paski.set(dok, pudlo);
    }

    // ------------------------------------------------------------ okno menu
    _buduj() {
        const box = this.menu.box;
        box.add_style_class_name('mist-start-okno');
        this.pole = new St.Entry({style_class: 'mist-start-pole', hint_text: T_PODP, can_focus: true, x_expand: true,
            primary_icon: new St.Icon({icon_name: 'system-search-symbolic', icon_size: 18})});
        this.pole.clutter_text.connect('text-changed', () => this._szukaj());
        this.pole.clutter_text.connect('activate', () => this._pierwszy?.());
        this.pole.clutter_text.connect('key-press-event', (_a, z) => {
            if (z.get_key_symbol() === Clutter.KEY_Down || z.get_key_symbol() === Clutter.KEY_Tab) {
                this.tresc.navigate_focus(null, St.DirectionType.TAB_FORWARD, false);
                return Clutter.EVENT_STOP;
            }
            if (z.get_key_symbol() === Clutter.KEY_Escape && this.pole.text) {
                this.pole.text = '';
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
        box.add_child(this.pole);

        this.glowka = new St.BoxLayout({style_class: 'mist-start-glowka', x_expand: true});
        this.tytul = new St.Label({style_class: 'mist-start-tytul', x_expand: true, y_align: Clutter.ActorAlign.CENTER});
        this.przel = new St.Button({style_class: 'mist-start-link', can_focus: true});
        this.przel.connect('clicked', () => this._strona(this.strona === 'start' ? 'wszystkie' : 'start'));
        this.glowka.add_child(this.tytul);
        this.glowka.add_child(this.przel);
        box.add_child(this.glowka);

        this.tresc = new St.BoxLayout({orientation: PION, x_expand: true, style_class: 'mist-start-tresc'});
        this.przewijanie = new St.ScrollView({child: this.tresc, x_expand: true, y_expand: true, hscrollbar_policy: St.PolicyType.NEVER, overlay_scrollbars: false, style_class: 'mist-przewijanie'});
        box.add_child(this.przewijanie);

        const dol = new St.BoxLayout({style_class: 'mist-start-dol', x_expand: true});
        const konto = AccountsService.UserManager.get_default().get_user(GLib.get_user_name());
        const awatar = new Avatar(konto, {iconSize: 34, styleClass: 'mist-konto-awatar'});
        const imie = new St.Label({style_class: 'mist-start-konto', y_align: Clutter.ActorAlign.CENTER, x_expand: true});
        const odswiez = () => { awatar.update(); imie.text = (konto.is_loaded && konto.get_real_name()) || GLib.get_real_name() || GLib.get_user_name(); litera(awatar, imie.text, 34); };
        konto.connectObject('notify::is-loaded', odswiez, 'changed', odswiez, imie);
        odswiez();
        this._imie = imie; this._odswiezKonto = odswiez;
        dol.add_child(awatar); dol.add_child(imie);
        const akcje = SystemActions.getDefault();
        const przycisk = (ikona, nazwa, klasa, co, tekst = false) => {
            const b = new St.Button({style_class: `mist-start-akcja ${klasa}`, can_focus: true, accessible_name: nazwa, y_align: Clutter.ActorAlign.CENTER});
            const h = new St.BoxLayout();
            h.add_child(new St.Icon({icon_name: ikona, icon_size: 18, y_align: Clutter.ActorAlign.CENTER}));
            if (tekst) h.add_child(new St.Label({text: nazwa, y_align: Clutter.ActorAlign.CENTER}));
            b.set_child(h);
            b.connect('notify::hover', () => tekst || (b.hover ? this._imie.set_text(nazwa) : this._odswiezKonto()));
            b.connect('clicked', () => { this.menu.close(BoxPointer.PopupAnimation.FULL); co(); });
            dol.add_child(b);
        };
        przycisk('emblem-system-symbolic', T_USTAWIENIA, '', () => Shell.AppSystem.get_default().lookup_app('org.gnome.Settings.desktop')?.activate());
        przycisk('system-log-out-symbolic', T_WYLOGUJ, '', () => akcje.activateLogout());
        przycisk('system-reboot-symbolic', T_RESTART, '', () => akcje.activateRestart());
        przycisk('system-shutdown-symbolic', T_WYLACZ, 'wylacz', () => akcje.activatePowerOff(), true);
        box.add_child(dol);
    }

    // Prawy przycisk na Starcie albo Super+X: skroty do narzedzi systemu, jak w Windows
    menuSystemu(zrodlo) {
        if (this._system?.isOpen) { this._system.close(); return; }
        this.menu.close(); this.szukajka.menu.close();
        const [, py] = zrodlo.get_transformed_position(), mon = Main.layoutManager.findMonitorForActor(zrodlo) ?? Main.layoutManager.primaryMonitor, gora = py < mon.y + mon.height / 2;
        if (this._system && this._system._zrodlo === zrodlo && this._system._gora === gora) { this._system.open(BoxPointer.PopupAnimation.FULL); return; }
        this._budujSystem(zrodlo, gora); this._system.open(BoxPointer.PopupAnimation.FULL);
    }
    // Menu powstaje raz, zaraz po starcie paska, wiec prawy przycisk pokazuje je od razu
    _budujSystem(zrodlo, gora) {
        this._system?.destroy();
        const m = this._system = new PopupMenu.PopupMenu(zrodlo, 0, gora ? St.Side.TOP : St.Side.BOTTOM); m._zrodlo = zrodlo; m._gora = gora; m.connect('destroy', () => { if (this._system === m) this._system = null; }); zrodlo.connect('destroy', () => { if (this._system === m) m.destroy(); });
        m.actor.add_style_class_name('mist-menu-systemu'); Main.uiGroup.add_child(m.actor); m.actor.hide();
        this._menSys ??= new PopupMenu.PopupMenuManager(this._zrodlo); this._menSys.addMenu(m);
        const program = id => { const a = Shell.AppSystem.get_default().lookup_app(id); if (a) this.uruchom(a); };
        const poz = (cel, t, ik, co) => { const i = new PopupMenu.PopupImageMenuItem(t, ik); i.connect('activate', co); cel.addMenuItem(i); };
        const [Z_APKI, Z_ZASIL, Z_SYSTEM, Z_URZ, Z_SIEC, Z_DYSKI, Z_ZADANIA, Z_URUCHOM, Z_ZAMKNIJ, Z_BLOKUJ, Z_USPIJ, Z_PULPIT] = SYSTEM[SYSTEM[kod] ? kod : 'en'].split('|');
        poz(m, Z_APKI, 'view-app-grid-symbolic', () => uruchom('mistos-ustawienia', 'programy:lista')); poz(m, Z_ZASIL, 'battery-symbolic', () => uruchom('mistos-ustawienia', 'zasilanie')); poz(m, Z_SYSTEM, 'computer-symbolic', () => uruchom('mistos-ustawienia', 'system'));
        poz(m, Z_URZ, 'video-display-symbolic', () => uruchom('mistos-urzadzenia')); poz(m, Z_SIEC, 'network-wired-symbolic', () => uruchom('mistos-ustawienia', 'siec')); poz(m, Z_DYSKI, 'drive-harddisk-symbolic', () => uruchom('mistos-ustawienia', 'system:dysk'));
        poz(m, 'Terminal', 'utilities-terminal-symbolic', () => program('mistos-terminal.desktop')); poz(m, 'Terminal (Administrator)', 'security-high-symbolic', () => program('mistos-terminal-admin.desktop'));
        m.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        poz(m, Z_ZADANIA, 'utilities-system-monitor-symbolic', () => program('mistos-zadania.desktop')); poz(m, T_USTAWIENIA, 'emblem-system-symbolic', () => uruchom('mistos-ustawienia')); poz(m, T_PLIKI, 'folder-symbolic', () => program('org.gnome.Nautilus.desktop'));
        poz(m, T_SZUKAJ, 'system-search-symbolic', () => GLib.idle_add(GLib.PRIORITY_DEFAULT, () => { this.szukajka.przelacz(zrodlo.get_parent()); return false; })); poz(m, Z_URUCHOM, 'media-playback-start-symbolic', () => Main.openRunDialog());
        m.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const akcje = SystemActions.getDefault(), pod = new PopupMenu.PopupSubMenuMenuItem(Z_ZAMKNIJ, true); pod.icon.icon_name = 'system-shutdown-symbolic'; m.addMenuItem(pod);
        poz(pod.menu, Z_BLOKUJ, 'system-lock-screen-symbolic', () => akcje.activateLockScreen()); poz(pod.menu, T_WYLOGUJ, 'system-log-out-symbolic', () => akcje.activateLogout()); poz(pod.menu, Z_USPIJ, 'weather-clear-night-symbolic', () => akcje.activateSuspend());
        poz(pod.menu, T_RESTART, 'system-reboot-symbolic', () => akcje.activateRestart()); poz(pod.menu, T_WYLACZ, 'system-shutdown-symbolic', () => akcje.activatePowerOff());
        poz(m, Z_PULPIT, 'user-desktop-symbolic', () => pokazPulpit());
    }

    _miejsce(pudlo, szer, wys) {
        const p = pudlo ?? [...this._paski.values()].find(x => x.mapped);
        const monitor = (p && Main.layoutManager.findMonitorForActor(p)) || Main.layoutManager.primaryMonitor;
        const obszar = Main.layoutManager.getWorkAreaForMonitor(monitor.index);
        let x = monitor.x + monitor.width / 2, y = monitor.y + monitor.height - 8, strona = St.Side.BOTTOM;
        if (p) {
            const [px, py] = p.get_transformed_position(), [pw, ph] = p.get_transformed_size();
            if (pw >= ph && py < monitor.y + monitor.height / 2) { x = px + pw / 2; y = py + ph + 4; strona = St.Side.TOP; }   // pasek u gory albo nakladka do gier
            else if (pw >= ph) { x = px + pw / 2; y = py - 4; }
            else if (px < monitor.x + monitor.width / 2) { x = px + pw + 4; y = py + 20; strona = St.Side.LEFT; }
            else { x = px - 4; y = py + 20; strona = St.Side.RIGHT; }
        }
        this._zrodlo.set_position(Math.round(x), Math.round(y));
        this.menu.actor._userArrowSide = this.menu.actor._arrowSide = this.menu._arrowSide = strona;
        this._szer = Math.min(szer, monitor.width - 24); const wy = Math.min(wys, obszar.height - 24); this._wierszy = WIERSZY(wy); this.menu.box.set_size(this._szer, wy);
    }
    _otworz() {
        this.pole.text = '';
        this._strona(this._poczatek(), true);
        this.menu.open(BoxPointer.PopupAnimation.FULL);
        const a = this.menu.actor, dy = a._arrowSide === St.Side.TOP ? -24 : 24;
        if (ruch()) { a.remove_transition('translation-y'); a.translation_y = dy; a.ease({translation_y: 0, duration: 200, mode: EASE_OUT_CUBIC}); }   // Start wysuwa sie z paska
        global.stage.set_key_focus(this.pole.clutter_text);
    }
    _poczatek() { return this._ust?.get_string('start-uklad') === 'wszystkie' ? 'wszystkie' : 'start'; }

    przelacz(pudlo = null) {
        if (this.menu.isOpen) { this.menu.close(BoxPointer.PopupAnimation.FULL); return; }
        this.szukajka.menu.close(); this._system?.close();
        const [kol, szer, wys] = ROZMIARY[this._ust?.get_string('start-rozmiar')] ?? ROZMIARY.sredni;
        const wlasne = this._ust?.get_int('start-kolumny') ?? 0;   // 0 = dobierz do wielkosci
        this.kolumny = wlasne || kol;
        this._miejsce(pudlo, wlasne ? Math.max(szer, wlasne * 102 + 40) : szer, wys);
        this._otworz();
    }

    uruchom(app) {
        this.przedUruchomieniem?.();
        this.menu.close(BoxPointer.PopupAnimation.FULL);
        Main.overview.hide();
        if (app.can_open_new_window() && app.get_n_windows() === 0) app.open_new_window(-1); else app.activate();
    }

    menuProgramu(kafel) {
        const m = new AppMenu(kafel, St.Side.TOP, {favoritesSection: true, showSingleWindows: false});
        m._updateDetailsVisibility = () => { m._detailsItem.visible = false; };   // zamiast tego Wlasciwosci MistOS
        m.setApp(kafel.app); dodatkiMenu(m, kafel.app);
        Main.uiGroup.add_child(m.actor);
        this._podmenu.addMenu(m);
        m.connect('activate', () => this.menu.close());
        m.connect('open-state-changed', (_m, o) => { if (!o) GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => { m.destroy(); if (this.menu.isOpen && this.strona === 'start') this._strona('start', false, false); return false; }); });
        m.open(BoxPointer.PopupAnimation.FULL);
    }

    // ------------------------------------------------------------ zawartosc
    _wyczysc() { this.tresc.destroy_all_children(); this._pierwszy = null; this.przewijanie.vadjustment.value = 0; }
    // wszystkie programy: ikona i cala nazwa w jednym wierszu
    _lista(lista, od, animuj) {
        lista.forEach((a, j) => {
            const b = new St.Button({style_class: 'mist-wiersz', can_focus: true, x_expand: true, button_mask: St.ButtonMask.ONE | St.ButtonMask.THREE, accessible_name: a.get_name()}), h = new St.BoxLayout({x_expand: true}), n = new St.Label({text: a.get_name(), style_class: 'mist-wiersz-tytul', y_align: Clutter.ActorAlign.CENTER});
            b.app = a; n.clutter_text.ellipsize = 3; const ik = a.create_icon_texture(30); h.add_child(ik); h.add_child(n); b.set_child(h);
            b.connect('clicked', (_b, ktory) => ktory === 3 ? this.menuProgramu(b) : this.uruchom(a)); b.connect('popup-menu', () => this.menuProgramu(b));
            this.tresc.add_child(b); if (animuj) wskok(b, od + j);
        });
    }
    _siatka(lista, od = 0, animuj = true) {
        const szer = Math.floor((this._szer - 58) / this.kolumny) - 2;   // tyle, zeby caly rzad zmiescil sie obok paska przewijania
        for (let i = 0; i < lista.length; i += this.kolumny) {
            const rzad = new St.BoxLayout({style_class: 'mist-rzad', x_expand: true, style: `margin-left: ${Math.max(0, Math.floor((this._szer - this.kolumny * szer) / 2) - 20)}px;`});   // siatka na srodku okna
            lista.slice(i, i + this.kolumny).forEach((a, j) => { const k = new Kafel(this, a, szer); rzad.add_child(k); if (animuj) wskok(k, od + i + j); });
            this.tresc.add_child(rzad);
        }
    }
    _strona(nazwa, _nowa = false, animuj = true) {
        this.strona = nazwa;
        this._wyczysc();
        this.glowka.show();
        this.tytul.text = nazwa === 'start' ? T_PRZYPIETE : T_WSZYSTKIE;
        this.przel.label = nazwa === 'start' ? `${T_WSZYSTKIE}  ›` : `‹  ${T_WROC}`;
        if (nazwa === 'start') {
            const ulubione = AppFavorites.getAppFavorites().getFavorites(), sa = new Set(ulubione.map(a => a.id));
            const czeste = Shell.AppUsage.get_default().get_most_used().filter(a => a.appInfo.should_show() && !sa.has(a.id));
            czeste.forEach(a => sa.add(a.id));
            const dodatki = ['mistos-nakladka', 'mistos-aktualizacje', 'mistos-ochrona', 'libreoffice-writer', 'libreoffice-calc', 'vlc', 'org.gnome.TextEditor', 'mistos-zadania', 'timeshift-gtk']
                .filter(i => !sa.has(`${i}.desktop`)).map(i => Shell.AppSystem.get_default().lookup_app(`${i}.desktop`)).filter(a => a);
            this._siatka([...ulubione, ...czeste, ...dodatki].slice(0, this.kolumny * this._wierszy), 0, animuj);
        } else {
            const grupy = new Map();
            for (const a of programy().sort((x, y) => x.get_name().localeCompare(y.get_name()))) {
                const l = zwykly(a.get_name())[0].toUpperCase(), g = /\p{L}/u.test(l) ? l : '#';
                if (!grupy.has(g)) grupy.set(g, []);
                grupy.get(g).push(a);
            }
            let n = 0;
            for (const [litera, lista] of grupy) {
                this.tresc.add_child(new St.Label({text: litera, style_class: 'mist-start-litera'}));
                this._lista(lista, n, animuj);
                n += lista.length;
            }
        }
    }

    _szukaj() {
        const q = this.pole.text.trim();
        this._anuluj.cancel();
        this._anuluj = new Gio.Cancellable();
        if (this._czas) { GLib.source_remove(this._czas); this._czas = 0; }
        if (!q) { if (this.strona === 'wyniki') this._strona('start'); return; }
        this.strona = 'wyniki';
        this._wyczysc();
        this.glowka.hide();
        const kawalki = zwykly(q).split(/\s+/), wiersze = [];
        const dodaj = (ikona, tytul, opis, akcja) => {
            const w = new Wiersz(this, ikona, tytul, opis, akcja);
            wiersze.push(w); this.tresc.add_child(w.actor); wskok(w.actor, wiersze.length);
            this._pierwszy ??= () => { this.menu.close(BoxPointer.PopupAnimation.FULL); w.akcja(); };
        };
        // programy: najpierw te, ktorych nazwa zaczyna sie od szukanego tekstu
        const ocena = a => { const n = zwykly(a.get_name()); return n.startsWith(kawalki[0]) ? 0 : n.includes(kawalki[0]) ? 1 : 2; };
        const system = Shell.AppSystem.get_default();
        const znalezione = new Set(Shell.AppSystem.search(q).flat());
        const lista = programy().filter(a => znalezione.has(a.id) || kawalki.every(k => zwykly(a.get_name()).includes(k))).sort((a, b) => ocena(a) - ocena(b)).slice(0, 6);
        const ai = () => dodaj(new St.Icon({icon_name: 'mistos-ai', icon_size: 30}), q, T_AI, () => zapytajAI('--pytanie', q));
        const mamAI = mistaiGotowy(), pytanie = q.endsWith('?') || q.split(/\s+/).length > 2;
        if (mamAI && pytanie) ai();
        // programy i strony ustawien razem, najlepiej pasujaca nazwa na gorze
        const panele = [...znalezione].filter(x => /-panel\.desktop$/.test(x) && x !== 'gnome-ubuntu-panel.desktop').map(x => system.lookup_app(x)).filter(a => a);
        for (const a of [...lista, ...panele].sort((x, y) => ocena(x) - ocena(y)).slice(0, 8)) {
            const panel = panele.includes(a);
            dodaj(a.create_icon_texture(30), a.get_name(), panel ? T_USTAWIENIA : a.get_description(), () => panel ? a.activate() : this.uruchom(a));
        }
        const siec = () => dodaj(new St.Icon({icon_name: 'mistos-web', icon_size: 30}), q, T_SIEC,
            () => Gio.AppInfo.launch_default_for_uri(`https://www.google.com/search?q=${encodeURIComponent(q)}`, global.create_app_launch_context(0, -1)));
        if (mamAI && !pytanie && q.length > 2) ai();
        siec();
        if (q.length > 1)
            this._czas = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 260, () => { this._czas = 0; this._pliki(q.split(/\s+/), this._anuluj, dodaj).catch(() => {}); return GLib.SOURCE_REMOVE; });
    }

    async _pliki(slowa, anuluj, dodaj) {
        const wolaj = (metoda, arg, typ) => new Promise((ok, zle) => Gio.DBus.session.call('org.gnome.Nautilus', '/org/gnome/Nautilus/SearchProvider', 'org.gnome.Shell.SearchProvider2', metoda, arg, new GLib.VariantType(typ),
            Gio.DBusCallFlags.NONE, 8000, anuluj, (p, r) => { try { ok(p.call_finish(r).recursiveUnpack()[0]); } catch (e) { zle(e); } }));
        const idy = (await wolaj('GetInitialResultSet', new GLib.Variant('(as)', [slowa]), '(as)')).slice(0, 5);
        if (!idy.length || anuluj.is_cancelled()) return;
        const meta = await wolaj('GetResultMetas', new GLib.Variant('(as)', [idy]), '(aa{sv})');
        if (anuluj.is_cancelled()) return;
        for (const m of meta) {
            let gicon = null;
            try { gicon = m.gicon ? Gio.Icon.new_for_string(m.gicon) : null; } catch { /* zostaje ikona ogolna */ }
            dodaj(new St.Icon({gicon, fallback_icon_name: 'text-x-generic', icon_size: 30}), m.name, m.description || T_PLIKI,
                () => Gio.DBus.session.call('org.gnome.Nautilus', '/org/gnome/Nautilus/SearchProvider', 'org.gnome.Shell.SearchProvider2', 'ActivateResult', new GLib.Variant('(sasu)', [m.id, slowa, global.get_current_time()]), null, Gio.DBusCallFlags.NONE, -1, null, null));
        }
    }
}

// Wyszukiwarka z paska zadan: osobne okno, bez przypietych programow i bez wylaczania. Szuka tym samym kodem co pole w Starcie.
class Szukajka {
    constructor(start) {
        this._start = start; this._ust = start._ust; this._zrodlo = start._zrodlo; this._podmenu = start._podmenu; this._anuluj = new Gio.Cancellable(); this.kolumny = 6;
        const m = this.menu = new PopupMenu.PopupMenu(this._zrodlo, 0.5, St.Side.BOTTOM); m.actor.add_style_class_name('mist-start'); m.actor.hide(); Main.uiGroup.add_child(m.actor);
        this._menadzer = new PopupMenu.PopupMenuManager(this._zrodlo); this._menadzer.addMenu(m); m.box.add_style_class_name('mist-start-okno'); m.box.add_style_class_name('mist-szukajka');
        this.pole = new St.Entry({style_class: 'mist-start-pole', hint_text: T_PODP, can_focus: true, x_expand: true, primary_icon: new St.Icon({icon_name: 'system-search-symbolic', icon_size: 18})});
        this.pole.clutter_text.connect('text-changed', () => this._szukaj()); this.pole.clutter_text.connect('activate', () => this._pierwszy?.());
        this.pole.clutter_text.connect('key-press-event', (_a, z) => {
            const k = z.get_key_symbol();
            if (k === Clutter.KEY_Down || k === Clutter.KEY_Tab) { this.tresc.navigate_focus(null, St.DirectionType.TAB_FORWARD, false); return Clutter.EVENT_STOP; }
            if (k === Clutter.KEY_Escape && this.pole.text) { this.pole.text = ''; return Clutter.EVENT_STOP; }
            return Clutter.EVENT_PROPAGATE;
        });
        this.glowka = new St.Widget({visible: false}); this.tresc = new St.BoxLayout({orientation: PION, x_expand: true, style_class: 'mist-start-tresc'});
        this.przewijanie = new St.ScrollView({child: this.tresc, x_expand: true, y_expand: true, hscrollbar_policy: St.PolicyType.NEVER, overlay_scrollbars: false, style_class: 'mist-przewijanie'}); m.box.add_child(this.pole); m.box.add_child(this.glowka); m.box.add_child(this.przewijanie);
        m.connect('open-state-changed', (_m, o) => { start._paski.forEach(p => p._szukaj?.[o ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked')); if (!o) this._anuluj.cancel(); });
    }
    _poczatek() { return 'start'; }
    _strona() {
        this.strona = 'start'; this._wyczysc(); const [,,,,,,,,,,,, naj, szybki] = SYSTEM[SYSTEM[kod] ? kod : 'en'].split('|'), S = Shell.AppSystem.get_default();
        const lista = [...new Set([...Shell.AppUsage.get_default().get_most_used().filter(a => a.appInfo.should_show()), ...AppFavorites.getAppFavorites().getFavorites()])].slice(0, 6);
        this.tresc.add_child(new St.Label({text: naj, style_class: 'mist-start-litera'})); this._siatka(lista, 0, false); this.tresc.add_child(new St.Label({text: szybki, style_class: 'mist-start-litera'}));
        for (const id of ['mistos-web.desktop', 'mistos-sklep.desktop', 'gnome-background-panel.desktop', 'gnome-wifi-panel.desktop', 'mistos-nakladka.desktop']) { const a = S.lookup_app(id); if (a) this.tresc.add_child(new Wiersz(this, a.create_icon_texture(30), a.get_name(), a.get_description(), () => this.uruchom(a)).actor); }
    }
    przelacz(pudlo) {
        if (!this.menu.isOpen) this._start.poSzukaniu?.();
        if (this.menu.isOpen) { this.menu.close(BoxPointer.PopupAnimation.FULL); return; }
        this._start.menu.close(); this._start._system?.close(); this._miejsce(pudlo, 640, 560); this._otworz();
    }
    uruchom(app) { this._start.przedUruchomieniem?.(); this.menu.close(BoxPointer.PopupAnimation.FULL); Main.overview.hide(); if (app.can_open_new_window() && app.get_n_windows() === 0) app.open_new_window(-1); else app.activate(); }
    zniszcz() { this._anuluj.cancel(); if (this._czas) GLib.source_remove(this._czas); this.menu.destroy(); }
}
for (const m of ['_szukaj', '_pliki', '_wyczysc', '_siatka', '_miejsce', '_otworz', 'menuProgramu']) Szukajka.prototype[m] = Start.prototype[m];
