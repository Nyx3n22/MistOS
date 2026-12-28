// Znaczek Steam obok baterii i sieci. Menu: biblioteka, sklep, tryb gier; "Usun znaczek" chowa go (wraca w Ustawieniach > Pasek).
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const PL = GLib.get_language_names()[0].startsWith('pl'), T = (p, e) => PL ? p : e;
const uruchom = p => { try { GLib.spawn_async(null, p, null, GLib.SpawnFlags.SEARCH_PATH, null); } catch (e) { Main.notifyError('Steam', e.message); } };

// oficjalna ikona Steam, pobierana raz ze sklepu Flathub; dopoki jej nie ma (brak internetu), zwykly pad
const PLIK = Gio.File.new_for_path(GLib.build_filenamev([GLib.get_user_cache_dir(), 'mistos', 'ikony', 'com.valvesoftware.Steam.png']));
const ikona = () => PLIK.query_exists(null) ? Gio.FileIcon.new(PLIK) : Gio.ThemedIcon.new('input-gaming-symbolic');

export class ZnaczekSteam {
    constructor(ust) {
        this._ust = ust; this._uid = ust.connect('changed::steam-znaczek', () => this._stan());
        this._app = Shell.AppSystem.get_default(); this._aid = this._app.connect('app-state-changed', () => this._wlasny()); this._pid = Main.panel._rightBox.connect('child-added', () => this._wlasny()); this._stan();
    }
    _stan() {
        const chce = this._ust.get_boolean('steam-znaczek');
        if (!chce || this._p) { if (!chce) this._usun(); return; }
        const p = this._p = new PanelMenu.Button(0.5, 'Steam'), obraz = new St.Icon({gicon: ikona(), style_class: 'system-status-icon'}); p.add_child(obraz);
        if (!PLIK.query_exists(null)) {
            this._plik = PLIK.monitor_file(Gio.FileMonitorFlags.NONE, null); this._plik.connect('changed', () => { obraz.gicon = ikona(); });
            uruchom(['/usr/lib/mistos/ikona-steam']);
        }
        const poz = (nazwa, ikona, co) => { const m = new PopupMenu.PopupImageMenuItem(nazwa, ikona); m.connect('activate', co); p.menu.addMenuItem(m); return m; };
        poz(T('Otwórz Steam', 'Open Steam'), 'system-run-symbolic', () => uruchom(['steam']));
        poz(T('Biblioteka gier', 'Game library'), 'view-grid-symbolic', () => uruchom(['steam', 'steam://open/games']));
        poz(T('Sklep Steam', 'Steam store'), 'folder-download-symbolic', () => uruchom(['steam', 'steam://store']));
        poz(T('Pobieranie', 'Downloads'), 'emblem-downloads-symbolic', () => uruchom(['steam', 'steam://open/downloads']));
        poz(T('Pełny ekran (Big Picture)', 'Full screen (Big Picture)'), 'view-fullscreen-symbolic', () => uruchom(['steam', 'steam://open/bigpicture']));
        this._zamknij = poz(T('Zamknij Steam', 'Quit Steam'), 'application-exit-symbolic', () => uruchom(['steam', '-shutdown']));
        p.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        poz(T('Usuń znaczek', 'Remove this icon'), 'list-remove-symbolic', () => { this._ust.set_boolean('steam-znaczek', false); Main.notify('Steam', T('Znaczek usunięty. Przywrócisz go w Ustawieniach: Personalizacja, Górny pasek.', 'Icon removed. Bring it back in Settings: Personalization, Top bar.')); });
        p.menu.connect('open-state-changed', () => { this._zamknij.visible = this._dziala(); });
        Main.panel.addToStatusArea('mist-steam', p, 0, 'right'); this._wlasny();
    }
    _dziala() { return this._app.get_running().some(a => /^(steam|com\.valvesoftware\.Steam)\.desktop$/.test(a.get_id())); }
    // uruchomiony Steam sam pokazuje swoja ikone w tym miejscu, wtedy nasza sie chowa, zeby nie bylo dwoch
    _wlasny() { if (this._p) this._p.visible = !Object.entries(Main.panel.statusArea).some(([k, v]) => k !== 'mist-steam' && /appindicator.*steam/i.test(k) && v?.visible !== false); }
    _usun() { this._plik?.cancel(); this._plik = null; this._p?.destroy(); this._p = null; }
    zniszcz() { this._ust.disconnect(this._uid); this._app.disconnect(this._aid); Main.panel._rightBox.disconnect(this._pid); this._usun(); }
}
