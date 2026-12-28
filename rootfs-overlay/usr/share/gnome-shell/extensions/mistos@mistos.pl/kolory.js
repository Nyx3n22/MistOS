// Kolory powloki MistOS: jasne albo ciemne, w szarosciach, z wyroznieniem czarno-bialym, systemowym lub wlasnym.
// Arkusz powstaje z biezacych ustawien i jest wczytywany obok stylesheet.css (tam sa tylko wymiary i ksztalty).
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const JASNE = {a: a => `rgba(0,0,0,${a})`, tlo: '250,250,251', pasek: '246,246,248', tekst: '#1d1d1f', tekst2: 'rgba(29,29,31,.64)', karta: 'rgba(255,255,255,.92)', pole: '#ffffff', mono: '#1d1d1f', monoT: '#ffffff', cien: '.20', zle: '#c4303a'};
const CIEMNE = {a: a => `rgba(255,255,255,${a})`, tlo: '34,34,36', pasek: '22,22,24', tekst: '#f5f5f7', tekst2: 'rgba(245,245,247,.64)', karta: 'rgba(255,255,255,.07)', pole: 'rgba(255,255,255,.09)', mono: '#f5f5f7', monoT: '#1d1d1f', cien: '.50', zle: '#ff8088'};
export const jasnosc = h => { const [r, g, b] = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255); return .299 * r + .587 * g + .114 * b; };

export function arkusz({ciemny, akcent, przezroczystosc}) {
    const K = ciemny ? CIEMNE : JASNE, A = akcent === 'mono' ? K.mono : /^#[0-9a-f]{6}$/i.test(akcent) ? akcent : '-st-accent-color';
    const AT = akcent === 'mono' ? K.monoT : A.startsWith('#') ? (jasnosc(A) > .62 ? '#1d1d1f' : '#ffffff') : '-st-accent-fg-color', kr = przezroczystosc ? .985 : 1   /* bez rozmycia tla mocniej przezroczyste menu pokazuje litery okien pod spodem */, w = '!important';
    return `
#panel { background-color: rgba(${K.pasek},${przezroczystosc ? .80 : 1}); color: ${K.tekst}; }
#panel .panel-button, #panel .panel-button StIcon, #panel .panel-button StLabel, #panel .panel-button .system-status-icon, #panel .clock-display, #panel .clock { color: ${K.tekst} ${w}; }
#panel .panel-button:hover, #panel .panel-button:active, #panel .panel-button:checked, #panel .panel-button:focus { background-color: ${K.a(.10)}; box-shadow: none ${w}; }
#panel .workspace-dot { background-color: ${K.tekst}; }
#panel.mist-gora-jasny { background-color: rgba(246,246,248,${przezroczystosc ? .84 : 1}); } #panel.mist-gora-jasny .panel-button, #panel.mist-gora-jasny .panel-button StIcon, #panel.mist-gora-jasny .clock { color: #1d1d1f ${w}; } #panel.mist-gora-jasny .workspace-dot { background-color: #1d1d1f; }
#panel.mist-gora-ciemny { background-color: rgba(22,22,24,${przezroczystosc ? .84 : 1}); }
#panel.mist-gora-kolor { background-color: ${A}; } #panel.mist-gora-kolor .panel-button, #panel.mist-gora-kolor .panel-button StIcon, #panel.mist-gora-kolor .clock { color: ${AT} ${w}; } #panel.mist-gora-kolor .workspace-dot { background-color: ${AT}; }
#panel.mist-gora-przezroczysty, #panel:overview { background-color: transparent; }
#overviewGroup { background-color: ${ciemny ? '#1a1a1c' : '#dfe0e4'}; } #overviewGroup .search-entry { background-color: ${K.pole}; color: ${K.tekst}; border: 1px solid ${K.a(.12)}; } #overviewGroup .search-entry StIcon, #overviewGroup .grid-search-result, #overviewGroup .overview-tile, #overviewGroup .page-indicator { color: ${K.tekst}; } #overviewGroup .search-section-content { background-color: ${K.karta}; color: ${K.tekst}; } #overviewGroup .workspace-background { background-color: transparent; }
#overviewGroup .search-entry StLabel.hint-text, #overviewGroup .list-search-result-description { color: ${K.tekst2} ${w}; } #searchResults .overview-tile:focus, #searchResults .overview-tile:selected, #searchResults .overview-tile:hover, #overviewGroup .list-search-result:focus, #overviewGroup .list-search-result:selected, #overviewGroup .list-search-result:hover, #overviewGroup .search-provider-icon:focus, #overviewGroup .search-provider-icon:hover { background-color: ${K.a(.10)} ${w}; color: ${K.tekst} ${w}; box-shadow: none ${w}; } #overviewGroup .grid-search-result .overview-icon { background-color: transparent ${w}; color: ${K.tekst} ${w}; box-shadow: none ${w}; } #overviewGroup .list-search-result, #overviewGroup .list-search-result-title, #overviewGroup .search-provider-icon, #overviewGroup .search-statustext { color: ${K.tekst}; }
#panel.mist-gora-ciemny .panel-button, #panel.mist-gora-ciemny .panel-button StIcon, #panel.mist-gora-ciemny .clock, #panel.mist-gora-przezroczysty .panel-button, #panel.mist-gora-przezroczysty .panel-button StIcon, #panel.mist-gora-przezroczysty .clock { color: #f5f5f7 ${w}; } #panel:overview .panel-button, #panel:overview .panel-button StIcon, #panel:overview .clock { color: ${K.tekst} ${w}; }
#panel.mist-gora-ciemny .workspace-dot, #panel.mist-gora-przezroczysty .workspace-dot { background-color: #f5f5f7; } #panel:overview .workspace-dot { background-color: ${K.tekst}; }

.popup-menu-content, .quick-settings, .datemenu-popover, .candidate-popup-content { background-color: rgba(${K.tlo},${kr}); color: ${K.tekst}; border: 1px solid ${K.a(.10)}; box-shadow: 0 5px 18px rgba(0,0,0,${K.cien}); }
.popup-menu-item { color: ${K.tekst}; } .popup-menu-item:hover, .popup-menu-item:focus, .popup-menu-item.selected { background-color: ${K.a(.075)}; color: ${K.tekst}; box-shadow: none ${w}; } .popup-menu-item:active { background-color: ${K.a(.13)}; }
.popup-separator-menu-item-separator { background-color: ${K.a(.10)}; }
.modal-dialog, .prompt-dialog, .run-dialog { background-color: rgba(${K.tlo},.99); color: ${K.tekst}; border: 1px solid ${K.a(.10)}; }
.modal-dialog .modal-dialog-button { background-color: ${K.a(.075)}; color: ${K.tekst}; } .modal-dialog .modal-dialog-button:hover { background-color: ${K.a(.12)}; } .modal-dialog .modal-dialog-button:default { background-color: ${A}; color: ${AT}; }
.modal-dialog StEntry { background-color: ${K.pole}; color: ${K.tekst}; border: 1px solid ${K.a(.16)}; } .modal-dialog StEntry:focus { border-color: ${A}; box-shadow: none ${w}; }
.message, .notification-banner, .events-button, .world-clocks-button, .weather-button { background-color: ${K.karta}; color: ${K.tekst}; }
.notification-banner { background-color: rgba(${K.tlo},.99); border: 1px solid ${K.a(.10)}; }
.osd-window .level { -barlevel-background-color: ${K.a(.16)}; -barlevel-active-background-color: ${A}; -barlevel-overdrive-color: ${K.zle}; }
.osd-window, .switcher-list, .dash-label { background-color: rgba(${K.tlo},.97); color: ${K.tekst}; border: 1px solid ${K.a(.10)}; }
.switcher-list .item-box, .switcher-list .item-box:hover, .switcher-list .item-box:focus, .switcher-list .item-box:active { background-color: transparent; color: ${K.tekst}; } .switcher-list .item-box:selected, .switcher-list .item-box:highlighted, .switcher-list .item-box:checked { background-color: ${K.a(.11)}; color: ${K.tekst}; box-shadow: none ${w}; }
.calendar .calendar-day, .calendar .calendar-day-heading { background-color: transparent; color: ${K.tekst}; } .calendar .calendar-day:hover, .calendar .calendar-day:focus { background-color: ${K.a(.09)}; } .calendar .calendar-weekend, .calendar .calendar-other-month, .calendar .calendar-day-heading { color: ${K.tekst2}; } .calendar .calendar-other-month { color: ${K.a(.32)}; }
#panel .clock { background-color: transparent ${w}; box-shadow: none ${w}; }
.calendar .calendar-today { background-color: ${A} ${w}; color: ${AT} ${w}; }
.slider { color: ${K.tekst}; -barlevel-background-color: ${K.a(.14)}; -barlevel-active-background-color: ${A}; } .toggle-switch:checked { background-color: ${A}; }

.quick-toggle, .quick-toggle-has-menu .quick-toggle { background-color: transparent ${w}; color: ${K.tekst} ${w}; box-shadow: none ${w}; }
.mist-kafelek { background-color: ${K.a(ciemny ? .085 : .055)} ${w}; } .mist-kafelek:hover { background-color: ${K.a(ciemny ? .13 : .09)} ${w}; }
.mist-kafelek .quick-toggle-icon { background-color: ${K.a(ciemny ? .13 : .10)}; color: ${K.tekst}; }
.mist-kafelek.wlaczony .quick-toggle-icon { background-color: ${A}; color: ${AT}; }
.mist-kafelek .quick-toggle-subtitle { color: ${K.tekst2}; }
.mist-kafelek .quick-toggle-menu-button { background-color: transparent ${w}; color: ${K.tekst2} ${w}; box-shadow: none ${w}; } .mist-kafelek .quick-toggle-menu-button:hover, .mist-kafelek .quick-toggle-menu-button:focus { background-color: ${K.a(.13)} ${w}; color: ${K.tekst} ${w}; }
.quick-settings .icon-button { background-color: ${K.a(ciemny ? .10 : .065)}; color: ${K.tekst}; } .quick-settings .icon-button:hover, .quick-settings .icon-button:focus { background-color: ${K.a(.15)}; }
.quick-toggle-menu { background-color: rgba(${K.tlo},1); color: ${K.tekst}; border: 1px solid ${K.a(.12)}; } .quick-toggle-menu .header .icon { background-color: ${K.a(.10)}; color: ${K.tekst}; } .quick-toggle-menu .header .icon.active { background-color: ${A}; color: ${AT}; }
.mist-konto { color: ${K.tekst}; } .mist-konto:hover, .mist-konto:focus { background-color: ${K.a(.09)}; } .mist-konto-awatar { background-color: ${K.a(.12)}; } .mist-suwak-procent { color: ${K.tekst2}; }
.quick-slider .slider-bin { background-color: ${K.a(ciemny ? .085 : .055)}; }

.mist-start-okno { background-color: rgba(${K.tlo},1); border: 1px solid ${K.a(.10)}; color: ${K.tekst}; box-shadow: 0 6px 20px rgba(0,0,0,${K.cien}); }
.mist-start-pole { background-color: ${K.pole}; border: 1px solid ${K.a(.14)}; color: ${K.tekst}; } .mist-start-pole:focus { border-color: ${A}; background-color: ${K.pole}; } .mist-start-pole StIcon, .mist-start-pole .hint-text { color: ${K.tekst2}; }
.mist-start-link, .mist-start-akcja { background-color: ${K.a(.07)}; color: ${K.tekst}; } .mist-start-link:hover, .mist-start-link:focus { background-color: ${A}; color: ${AT}; } .mist-start-akcja:hover, .mist-start-akcja:focus { background-color: ${K.a(.14)}; }
.mist-start-akcja.wylacz { background-color: ${K.a(.07)}; color: ${K.zle}; } .mist-start-akcja.wylacz:hover, .mist-start-akcja.wylacz:focus { background-color: #d9434e; color: #fff; }
.mist-przewijanie StScrollBar StButton#vhandle { background-color: ${K.a(.22)}; } .mist-przewijanie StScrollBar StButton#vhandle:hover { background-color: ${K.a(.38)}; }
.mist-start-litera, .mist-wiersz-opis { color: ${K.tekst2}; } .mist-wiersz-ikona { color: ${K.tekst}; } .mist-start-dol { border-top: 1px solid ${K.a(.10)}; }
.mist-kafel:hover .mist-kafel-pole, .mist-kafel:focus .mist-kafel-pole, .mist-wiersz:hover, .mist-wiersz:focus { background-color: ${K.a(.075)}; } .mist-kafel:active .mist-kafel-pole, .mist-wiersz:active { background-color: ${K.a(.14)}; }
.mist-start-przycisk:hover, .mist-start-przycisk:focus { background-color: rgba(255,255,255,.14); } .mist-start-przycisk:checked { background-color: rgba(255,255,255,.22); }
.mist-pasek.na-jasnym .mist-start-przycisk:hover { background-color: rgba(0,0,0,.08); } .mist-pasek.na-jasnym .mist-start-przycisk:checked { background-color: rgba(0,0,0,.13); }
.mist-szukaj { background-color: rgba(255,255,255,.13); border: 1px solid rgba(255,255,255,.14); color: #f5f5f7; } .mist-szukaj:hover, .mist-szukaj:focus { background-color: rgba(255,255,255,.22); }
.mist-pasek.na-jasnym .mist-szukaj { background-color: rgba(255,255,255,.80); border: 1px solid rgba(0,0,0,.11); color: #1d1d1f; } .mist-pasek.na-jasnym .mist-szukaj:hover, .mist-pasek.na-jasnym .mist-szukaj:focus { background-color: #fff; border-color: rgba(0,0,0,.24); }
`;
}

export class Kolory {
    constructor(ust) {
        this._ust = ust; this._nr = 0; this._plik = null;
        this._ifc = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._ids = [this._ifc.connect('changed::color-scheme', () => this.ustaw())];
        this._u = ['akcent', 'przezroczystosc'].map(k => ust.connect(`changed::${k}`, () => this.ustaw()));
        this.ustaw();
    }
    get ciemny() { return this._ifc.get_string('color-scheme') === 'prefer-dark'; }
    ustaw() {
        const t = St.ThemeContext.get_for_stage(global.stage).get_theme(), kat = GLib.build_filenamev([GLib.get_user_runtime_dir(), 'mistos']);
        GLib.mkdir_with_parents(kat, 0o700);
        const plik = Gio.File.new_for_path(`${kat}/powloka-${this._nr++ % 2}.css`);   // dwie nazwy na zmiane, bo motyw pamieta plik po nazwie
        GLib.file_set_contents(plik.get_path(), arkusz({ciemny: this.ciemny, akcent: this._ust.get_string('akcent'), przezroczystosc: this._ust.get_boolean('przezroczystosc')}));
        if (this._plik) t.unload_stylesheet(this._plik);
        t.load_stylesheet(plik); this._plik = plik;
        Main.layoutManager.uiGroup[this.ciemny ? 'remove_style_class_name' : 'add_style_class_name']('mist-jasny');
        this.poZmianie?.();
    }
    zniszcz() {
        this._ids.forEach(i => this._ifc.disconnect(i)); this._u.forEach(i => this._ust.disconnect(i));
        if (this._plik) St.ThemeContext.get_for_stage(global.stage).get_theme().unload_stylesheet(this._plik);
        Main.layoutManager.uiGroup.remove_style_class_name('mist-jasny');
    }
}
