// Zywa tapeta MistOS: te same fale co na klasycznej tapecie, ale plyna. Kazda warstwa rysuje sie raz, potem tylko sie przesuwa.
import Clutter from 'gi://Clutter';
import cairo from 'cairo';
import GLib from 'gi://GLib';
import St from 'gi://St';

// te same liczby co FALE w grafika/tapety.py: wysokosc, amplituda, fazy; ostatnia to czas jednego okrazenia w sekundach
const FALE = [[.34, .115, .4, 2.1, 210], [.46, .105, 2.3, .6, -170], [.58, .100, 4.4, 3.4, 140], [.70, .090, .9, 5.2, -115], [.83, .075, 3.2, 1.5, 95]];
// tlo gora, tlo dol, grzbiet, glebia, cien
export const BARWY = {
    '0-klasyczna-jasna': [[252, 252, 253], [226, 226, 230], [255, 255, 255], [208, 208, 213], .17], '0-klasyczna-szara': [[150, 151, 156], [112, 113, 118], [186, 187, 192], [98, 99, 104], .26], '0-klasyczna-ciemna': [[30, 30, 32], [16, 16, 18], [78, 78, 83], [17, 17, 19], .55],
    '1-mgla': [[8, 22, 33], [70, 128, 136], [112, 170, 174], [10, 40, 50], .34], '2-swit': [[92, 124, 176], [255, 205, 178], [222, 168, 178], [88, 62, 106], .26], '3-noc': [[6, 8, 26], [40, 44, 100], [76, 80, 152], [14, 16, 48], .40], '4-zachod': [[52, 28, 84], [255, 138, 92], [206, 92, 104], [62, 28, 62], .32],
    '5-las': [[22, 48, 44], [130, 170, 132], [110, 158, 122], [20, 54, 44], .32], '6-grafit': [[20, 22, 26], [82, 90, 100], [116, 124, 134], [30, 34, 42], .36], '7-neon': [[20, 6, 44], [160, 40, 150], [190, 60, 214], [44, 18, 90], .38], '8-lod': [[150, 190, 230], [232, 246, 255], [236, 248, 255], [140, 180, 218], .20],
    '9-pustynia': [[64, 110, 150], [255, 214, 150], [240, 184, 124], [140, 78, 52], .26], 'a-ocean': [[4, 20, 52], [26, 110, 160], [60, 160, 204], [8, 44, 92], .36], 'b-wisnia': [[120, 72, 112], [255, 198, 214], [244, 176, 200], [140, 70, 112], .26], 'c-zorza': [[4, 14, 30], [24, 94, 100], [54, 180, 150], [10, 48, 62], .38],
};
const T = 2 * Math.PI, LEKKO = global.backend?.is_rendering_hardware_accelerated?.() === false;
// tryb lekki (slaby komputer): te same fale, ale nieruchome
const NIERUCHOME = (() => { try { return new TextDecoder().decode(GLib.file_get_contents('/run/mistos/lekko')[1]).trim() === '1'; } catch { return false; } })();
const kol = (c, a, b, k, al = 1) => c.setSourceRGBA(...[0, 1, 2].map(i => (a[i] * (1 - k) + b[i] * k) / 255), al);

// po minucie bez dotykania komputera fale staja: nie zjadaja baterii ani procesora, gdy nikt nie patrzy
const bezczynny = () => global.backend.get_core_idle_monitor().get_idletime() > 60000;

export class ZywaTapeta {
    // rodzic: gdzie wstawic; m: {x, y, width, height}; barwy: jedna z BARWY; tempo: mnoznik; ruch: 'tak', 'nie' albo 'auto' (stoi tylko w trybie lekkim)
    constructor(rodzic, m, barwy, tempo = 1, ruch = 'auto') {
        this.aktor = new Clutter.Actor({x: m.x, y: m.y, width: m.width, height: m.height, clip_to_allocation: true, reactive: false, layout_manager: new Clutter.FixedLayout()});
        const [gora, dol, grzbiet, glebia, cien] = barwy, W = m.width, H = m.height, okres = Math.round(W * 1.4); this._barwy = barwy;
        this._rysunek(this.aktor, W, H, c => { const g = new cairo.LinearGradient(0, 0, 0, H); g.addColorStopRGB(0, ...gora.map(v => v / 255)); g.addColorStopRGB(1, ...dol.map(v => v / 255)); c.setSource(g); c.paint(); });
        this._warstwy = FALE.map(([b, a, f1, f2, czas]) => {
            const y0 = Math.floor(H * (b - a - .11)), h = Math.max(1, H - y0 + 24), y = x => H * (b + a * (.62 * Math.sin(T * x / okres + f1) + .38 * Math.sin(2 * T * x / okres + f2))) - y0;
            const s = this._rysunek(this.aktor, okres + W, h, (c, w) => {
                const sciezka = d => { c.moveTo(-2, h + 2); for (let x = -2; x <= w + 12; x += 10) c.lineTo(x, y(x) + d); c.lineTo(w + 12, h + 2); c.closePath(); };
                for (let i = 40; i > 0; i--) { sciezka(-i * H * .0034); c.setSourceRGBA(0, 0, 0, cien * .0021 * (41 - i) ** .95); c.fill(); }
                const n = 90; for (let i = 0; i < n; i++) { sciezka(H * .42 * (i / n) ** 1.3); kol(c, grzbiet, glebia, i / (n - 1)); c.fill(); }
            });
            s.y = y0; return {s, y0, okres, v: okres / (czas / tempo), x: 0, f: f1};
        });
        rodzic.add_child(this.aktor); this._t = 0; this._ost = GLib.get_monotonic_time();
        this._czas = (ruch === 'auto' ? NIERUCHOME : ruch === 'nie') ? 0 : GLib.timeout_add(GLib.PRIORITY_LOW, LEKKO ? 125 : 33, () => { this._krok(); return GLib.SOURCE_CONTINUE; });
        this.aktor.connect('destroy', () => this._stop()); this._krok();
    }
    _rysunek(rodzic, w, h, rysuj) {
        const d = new St.DrawingArea({width: w, height: h}); d.connect('repaint', a => { const c = a.get_context(), [sw, sh] = a.get_surface_size(); rysuj(c, sw, sh); c.$dispose(); }); rodzic.add_child(d); return d;
    }
    _krok() {
        const n = GLib.get_monotonic_time(), dt = Math.min(.2, (n - this._ost) / 1e6); this._ost = n;
        if (this._t && (!this.aktor.mapped || this.pauza?.() || bezczynny())) return;
        this._t += dt;
        for (const l of this._warstwy) { l.x = ((l.x + l.v * dt) % l.okres + l.okres) % l.okres; l.s.translation_x = -l.x; l.s.translation_y = 9 * Math.sin(this._t * .35 + l.f); }
    }
    _stop() { if (this._czas) GLib.source_remove(this._czas); this._czas = 0; }
    zniszcz() { this._stop(); this.aktor.destroy(); }
}
export function barwyTapety(uri, ciemny) {
    const n = (uri ?? '').replace(/^.*\//, '').replace(/\.jpg$/, ''); return BARWY[n] ?? BARWY[ciemny ? '0-klasyczna-ciemna' : '0-klasyczna-jasna'];
}
export const jasneTlo = b => (b[0][0] * .3 + b[0][1] * .59 + b[0][2] * .11) > 150;
