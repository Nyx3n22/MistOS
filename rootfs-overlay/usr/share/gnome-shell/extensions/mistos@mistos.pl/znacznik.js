// Znacznik otwartego programu na pasku. Rysujemy go sami, w osobnym pasie miedzy ikona a krawedzia pola, wiec przy kazdej wielkosci ikon
// i po kazdej stronie ekranu stoi obok ikony, a nie na niej. Ksztalt, kolor i wielkosc sa w Ustawieniach.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import Shell from 'gi://Shell';
import St from 'gi://St';
import {ruch} from './ruch.js';

const {START, CENTER, END} = Clutter.ActorAlign, S = St.Side, H = Clutter.Orientation.HORIZONTAL, V = Clutter.Orientation.VERTICAL;
const SKALA = {maly: .8, sredni: 1, duzy: 1.3};
const kolory = new Map();   // kolor wziety z ikony programu, liczony raz

// najmocniejszy kolor ikony: srednia pikseli wazona nasyceniem
function zIkony(app) {
    const id = app.get_id(); if (kolory.has(id)) return kolory.get(id); let k = null;
    try {
        const p = new St.IconTheme().lookup_by_gicon_for_scale(app.get_icon(), 48, 1, 0).load_icon(), d = p.get_pixels(), n = p.get_n_channels(), rs = p.get_rowstride(); let r = 0, g = 0, b = 0, w = 0;
        for (let y = 0; y < p.get_height(); y += 2) for (let x = 0; x < p.get_width(); x += 2) { const i = y * rs + x * n, a = n > 3 ? d[i + 3] / 255 : 1, mx = Math.max(d[i], d[i + 1], d[i + 2]), mn = Math.min(d[i], d[i + 1], d[i + 2]), s = mx ? (mx - mn) / mx : 0, m = a * s * s * mx; r += d[i] * m; g += d[i + 1] * m; b += d[i + 2] * m; w += m; }
        if (w > 500) k = `rgb(${[r, g, b].map(x => Math.round(x / w)).join(',')})`;
    } catch { /* ikona bez pliku */ }
    kolory.set(id, k); return k;
}

class Znacznik {
    constructor(z, dok, ikona) {
        this._z = z; this._dok = dok; this._ik = ikona; this.app = ikona.app; this.pud = new St.BoxLayout({style_class: 'mist-znacznik', x_expand: true, y_expand: true, reactive: false}); ikona._iconContainer.add_child(this.pud);
        this._ids = [[this.app, this.app.connect('windows-changed', () => this.stan())], [this.app, this.app.connect('notify::state', () => this.stan())]];
        ikona.connect('destroy', () => this.odepnij(true)); this.buduj();
    }
    get strona() { return this._dok.position ?? this._dok._position ?? S.BOTTOM; }
    buduj() {
        const s = this.strona, pion = s === S.LEFT || s === S.RIGHT; this.pion = pion; this.pud.orientation = pion ? V : H;
        this.pud.x_align = s === S.LEFT ? START : s === S.RIGHT ? END : CENTER; this.pud.y_align = s === S.TOP ? START : s === S.BOTTOM ? END : CENTER;
        this.pud.style = `spacing: 3px; margin-${{[S.TOP]: 'top', [S.BOTTOM]: 'bottom', [S.LEFT]: 'left', [S.RIGHT]: 'right'}[s]}: 2px;`; this.pud.destroy_all_children(); this._k = []; this.stan(false);
    }
    // [ile elementow, dlugosc, grubosc, promien] dla ksztaltu i stanu
    _wymiar(jaki, okna, aktywny) {
        const m = SKALA[this._z.wielkosc] ?? 1, p = x => Math.max(2, Math.round(x * m)), tor = Math.max(18, this._ik.icon?.iconSize ?? 40);
        if (jaki === 'kropki') return [Math.min(3, okna), p(5), p(5)];
        if (jaki === 'linia') return [1, aktywny ? tor : Math.round(tor * .6), p(3)];
        if (jaki === 'poswiata') return [1, aktywny ? p(22) : p(12), p(4)];
        return [1, aktywny ? p(20) : p(8), p(3)];
    }
    stan(plynnie = true) {
        if (!this.pud || this._ik._mistKoniec) return;
        const jaki = this._z.ksztalt, okna = this.app.get_windows().filter(w => !w.skip_taskbar).length, dziala = this.app.state !== Shell.AppState.STOPPED && okna > 0, aktywny = dziala && this._z.aktywny === this.app; this.pud.visible = dziala && jaki !== 'brak'; if (!this.pud.visible) return;
        const [ile, dl, gr] = this._wymiar(jaki, okna, aktywny), kolor = this._z.kolor(this.app), ozywa = plynnie && ruch() && this.pud.mapped;
        while (this._k.length > ile) this._k.pop().destroy();
        while (this._k.length < ile) { const w = new St.Widget({x_align: CENTER, y_align: CENTER, reactive: false}); this.pud.add_child(w); this._k.push(w); w.set_size(gr, gr); }
        for (const w of this._k) {
            w.style = `background-color: ${kolor}; border-radius: 99px;${jaki === 'poswiata' ? ` box-shadow: 0 0 ${aktywny ? 9 : 6}px ${aktywny ? 2 : 1}px ${kolor};` : ''}`;
            const cel = {width: this.pion ? gr : dl, height: this.pion ? dl : gr, opacity: aktywny ? 255 : jaki === 'kropki' ? 150 : 175}; w.remove_all_transitions();
            if (ozywa) w.ease({...cel, duration: 170, mode: Clutter.AnimationMode.EASE_OUT_CUBIC}); else w.set(cel);
        }
    }
    odepnij(zniknal = false) { for (const [o, i] of this._ids) o.disconnect(i); this._ids = []; if (!zniknal) this.pud?.destroy(); this.pud = null; this._z.lista.delete(this); }
}

export class Znaczniki {
    constructor(ust, pasek) {
        this._ust = ust; this._pasek = pasek; this.lista = new Set(); this._doki = new Map(); this._ciemny = false; const tr = this._tr = Shell.WindowTracker.get_default(); this.aktywny = tr.focus_app;
        this._fid = tr.connect('notify::focus-app', () => { const s = this.aktywny; this.aktywny = tr.focus_app; for (const z of this.lista) if (z.app === s || z.app === this.aktywny) z.stan(); });
        this._uid = ['znacznik', 'znacznik-kolor', 'znacznik-wielkosc', 'akcent', 'pasek-styl'].map(k => ust.connect(`changed::${k}`, () => this.odswiez()));
        this._ifc = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'}); this._iid = ['accent-color', 'icon-theme'].map(k => this._ifc.connect(`changed::${k}`, () => { kolory.clear(); this.odswiez(); }));
    }
    get ksztalt() { const z = this._ust.get_string('znacznik'); return z === 'auto' ? this._pasek.windows ? 'kreska' : 'kropki' : z; }
    get wielkosc() { return this._ust.get_string('znacznik-wielkosc'); }
    kolor(app) {
        const k = this._ust.get_string('znacznik-kolor'), a = this._ust.get_string('akcent'), zwykly = this._ciemny ? 'rgb(44,44,48)' : 'rgb(240,240,244)';
        if (/^#[0-9a-f]{6}$/i.test(k)) return k; if (k === 'ikona') return zIkony(app) ?? zwykly; if (k === 'akcent') return /^#[0-9a-f]{6}$/i.test(a) ? a : a === 'mono' ? zwykly : '-st-accent-color'; return zwykly;
    }
    naJasnym(j) { if (this._ciemny === j) return; this._ciemny = j; this.odswiez(); }
    odswiez() { for (const z of [...this.lista]) z.buduj(); }
    dodaj(dok) {
        const b = dok.dash?._box; if (!b || this._doki.has(dok)) return; const el = e => { const i = e.child; if (!i?.app || !i._iconContainer || [...this.lista].some(z => z._ik === i)) return; this.lista.add(new Znacznik(this, dok, i)); };
        b.get_children().forEach(el); this._doki.set(dok, b.connect('child-added', (_b, e) => el(e))); dok.connect('destroy', () => this._doki.delete(dok));
    }
    zniszcz() {
        this._tr.disconnect(this._fid); this._uid.forEach(i => this._ust.disconnect(i)); this._iid.forEach(i => this._ifc.disconnect(i));
        for (const [d, i] of this._doki) d.dash?._box?.disconnect(i); this._doki.clear(); for (const z of [...this.lista]) z.odepnij();
    }
}
