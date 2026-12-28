// Chmurka Skyfold obok sieci: stan synchronizacji i najwazniejsze czynnosci. Widac ja tylko, gdy dysk w chmurze jest polaczony.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {uruchom} from './ruch.js';

const PL = /^(pl|csb|szl)/.test(GLib.get_language_names()[0]), T = (p, e) => PL ? p : e;
const PLIK = Gio.File.new_for_path(GLib.build_filenamev([GLib.get_user_state_dir(), 'mistos', 'skyfold.json']));

export class Skyfold {
    constructor() {
        const kat = PLIK.get_parent(); try { kat.make_directory_with_parents(null); } catch { /* juz jest */ }
        // plik jest podmieniany, wiec pilnowany jest katalog
        this._mon = kat.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, null); this._mid = this._mon.connect('changed', (_m, f, g) => { if ([f, g].some(x => x?.get_basename() === 'skyfold.json')) this._czytaj(); });
        this._czytaj();
    }
    _czytaj() {
        PLIK.load_contents_async(null, (f, r) => {
            let d = null; try { d = JSON.parse(new TextDecoder().decode(f.load_contents_finish(r)[1])); } catch { /* niepolaczony */ }
            if (!this._mon) return;
            if (!d?.stan || d.stan === 'wylogowany') { this._p?.destroy(); this._p = null; return; }
            this._d = d; this._p || this._zbuduj(); this._pokaz();
        });
    }
    _zbuduj() {
        const p = this._p = new PanelMenu.Button(0.5, 'Skyfold'); this._ik = new St.Icon({icon_name: 'mistos-skyfold-symbolic', style_class: 'system-status-icon'}); p.add_child(this._ik);
        this._op = new PopupMenu.PopupMenuItem('', {reactive: false, can_focus: false}); p.menu.addMenuItem(this._op); p.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const poz = (n, i, co) => { const m = new PopupMenu.PopupImageMenuItem(n, i); m.connect('activate', co); p.menu.addMenuItem(m); return m; };
        this._dec = poz(T('Zdecyduj o usuniętych plikach', 'Decide about deleted files'), 'dialog-question-symbolic', () => uruchom('mistos-ustawienia', 'skyfold'));
        poz(T('Otwórz folder', 'Open folder'), 'folder-symbolic', () => uruchom('mistos-skyfold', 'folder')); this._ter = poz(T('Synchronizuj teraz', 'Sync now'), 'view-refresh-symbolic', () => uruchom('mistos-skyfold', 'teraz'));
        this._wst = poz('', 'media-playback-pause-symbolic', () => uruchom('mistos-skyfold', this._d.stan === 'wstrzymany' ? 'wznow' : 'wstrzymaj')); poz(T('Ustawienia Skyfold', 'Skyfold settings'), 'emblem-system-symbolic', () => uruchom('mistos-ustawienia', 'skyfold'));
        p.menu.connect('open-state-changed', () => this._pokaz()); Main.panel.addToStatusArea('mist-skyfold', p, 0, 'right');
    }
    _pokaz() {
        const d = this._d, m = d.kiedy ? Math.floor((Date.now() / 1000 - d.kiedy) / 60) : -1, kiedy = m < 0 ? '' : m < 2 ? T('przed chwilą', 'just now') : m < 60 ? T(`${m} min temu`, `${m} min ago`) : GLib.DateTime.new_from_unix_local(d.kiedy).format('%-d.%m, %H:%M');
        const zle = ['blad', 'pytanie'].includes(d.stan); this._ik.icon_name = zle ? 'mistos-skyfold-blad-symbolic' : d.stan === 'praca' && d.co ? 'mistos-skyfold-praca-symbolic' : 'mistos-skyfold-symbolic'; this._ik.opacity = ['wstrzymany', 'offline', 'limit'].includes(d.stan) ? 120 : 255;
        this._op.label.text = {ok: T('Zsynchronizowane', 'Up to date') + (kiedy ? `, ${kiedy}` : ''), praca: d.co ? `${d.co === 'wyslij' ? T('Wysyłam', 'Uploading') : T('Pobieram', 'Downloading')}: ${d.ile ?? 0}%` : T('Sprawdzam zmiany…', 'Checking for changes…'), wstrzymany: T('Wstrzymane', 'Paused'), limit: T('Czeka na sieć bez limitu', 'Waiting for an unmetered network'), offline: d.dysk ? T('Podłącz dysk z folderem Skyfold', 'Connect the drive with the Skyfold folder') : T('Brak połączenia', 'Offline'), pytanie: T(`Zniknęło ${d.ile} z ${d.z} plików`, `${d.ile} of ${d.z} files disappeared`), blad: T('Błąd synchronizacji', 'Sync error')}[d.stan] ?? 'Skyfold';
        this._dec.visible = d.stan === 'pytanie'; this._ter.visible = !['wstrzymany', 'praca'].includes(d.stan); this._wst.label.text = d.stan === 'wstrzymany' ? T('Wznów', 'Resume') : T('Wstrzymaj', 'Pause'); this._wst.setIcon(d.stan === 'wstrzymany' ? 'media-playback-start-symbolic' : 'media-playback-pause-symbolic');
    }
    zniszcz() { this._mon?.disconnect(this._mid); this._mon?.cancel(); this._mon = null; this._p?.destroy(); this._p = null; }
}
