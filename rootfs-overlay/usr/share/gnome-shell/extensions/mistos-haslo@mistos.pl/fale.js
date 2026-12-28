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

// po pieciu minutach bez dotykania komputera fale staja: nie zjadaja baterii ani procesora, gdy nikt nie patrzy
const bezczynny = () => global.backend.get_core_idle_monitor().get_idletime() > 300000;

// Zegar animacji tla. Z karta graficzna rowne tempo; bez niej sam mierzy, ile kosztuje klatka, i zwalnia tak, zeby tlo nie zabieralo procesora programom.
export class Zegar {
    constructor(co, krok, {udzial = .12, max = 400} = {}) {
        this._co = co; this._krok = krok; this._max = max; this._udzial = udzial; this._sr = 0; this._id = 0; this.wolniej = 1;
        if (LEKKO) { const s = global.stage; let t0 = 0; this._syg = [s.connect('before-paint', () => { t0 = GLib.get_monotonic_time(); }), s.connect('after-paint', () => { if (t0 && this._swieze) { const d = (GLib.get_monotonic_time() - t0) / 1000; this._sr = this._sr ? this._sr * .8 + d * .2 : d; this._swieze = false; } })]; }
        this._ost = GLib.get_monotonic_time(); this._dalej();
    }
    // gdy jedna klatka zajmuje komputerowi ponad 130 ms, plynnego ruchu i tak nie bedzie: obraz stoi, a co 15 s sprawdzamy, czy cos sie zmienilo
    get zaWolny() { return LEKKO && this._sr > 130; }
    get przerwa() { if (this.zaWolny) { this._sr *= .75; return 15000; } return LEKKO ? Math.round(Math.min(this._max, Math.max(this._krok, this._sr / this._udzial) * this.wolniej)) : this._krok; }
    _dalej() { this._id = GLib.timeout_add(GLib.PRIORITY_LOW, this.przerwa, () => { const n = GLib.get_monotonic_time(), dt = Math.min(.4, (n - this._ost) / 1e6); this._ost = n; this._id = 0; this._swieze = this._co(dt) !== false; if (!this._koniec) this._dalej(); return GLib.SOURCE_REMOVE; }); }
    stop() { this._koniec = true; if (this._id) GLib.source_remove(this._id); this._id = 0; this._syg?.forEach(i => global.stage.disconnect(i)); this._syg = null; }
}

// jedna fala: pasek szeroki na okres + ekran, narysowany raz; sk = ile razy pomniejszony
function rysujFale(c, w, h, H, sk, okres, y0, [b, a, f1, f2], [, , grzbiet, glebia, cien]) {
    const y = x => H * (b + a * (.62 * Math.sin(T * x / okres + f1) + .38 * Math.sin(2 * T * x / okres + f2))) - y0;
    const sciezka = d => { c.moveTo(-2, h + 2); for (let x = -2; x <= w + 12; x += 10 / sk) c.lineTo(x, (y(x * sk) + d) / sk); c.lineTo(w + 12, h + 2); c.closePath(); };
    const m = sk > 1 ? 2 : 1;   // na pomniejszonym rysunku polowa warstw cienia wystarczy
    for (let i = 40; i > 0; i -= m) { sciezka(-i * H * .0034); c.setSourceRGBA(0, 0, 0, m * cien * .0021 * (41 - i) ** .95); c.fill(); }
    const n = 90 / m; for (let i = 0; i < n; i++) { sciezka(H * .42 * (i / n) ** 1.3); kol(c, grzbiet, glebia, i / (n - 1)); c.fill(); }
}
const niebo = (c, w, h, [gora, dol]) => { const g = new cairo.LinearGradient(0, 0, 0, h); g.addColorStopRGB(0, ...gora.map(v => v / 255)); g.addColorStopRGB(1, ...dol.map(v => v / 255)); c.setSource(g); c.paint(); };

export class ZywaTapeta {
    // rodzic: gdzie wstawic; m: {x, y, width, height}; barwy: jedna z BARWY; tempo: mnoznik; ruch: 'tak', 'nie' albo 'auto' (stoi tylko w trybie lekkim)
    constructor(rodzic, m, barwy, tempo = 1, ruch = 'auto') {
        this.aktor = new Clutter.Actor({x: m.x, y: m.y, width: m.width, height: m.height, clip_to_allocation: true, reactive: false, layout_manager: new Clutter.FixedLayout()});
        const W = m.width, H = m.height, okres = Math.round(W * 1.4); this._barwy = barwy; this._t = 0;
        // bez karty graficznej skladanie pieciu wielkich warstw zajmowalo prawie caly rdzen. Obraz sklada wiec cairo w 1/3 wielkosci, a powloka tylko go rozciaga (kilka razy taniej)
        const sk = LEKKO ? 3 : 1;
        this._warstwy = FALE.map(f => {
            const [b, a, f1, , czas] = f, y0 = Math.floor(H * (b - a - .11)), h = Math.max(1, H - y0 + 24), l = {y0, okres, v: okres / (czas / tempo), x: 0, y: 0, f: f1};
            if (LEKKO) { const w = Math.ceil((okres + W) / sk) + 2, hh = Math.ceil(h / sk); l.obraz = new cairo.ImageSurface(cairo.Format.ARGB32, w, hh); const c = new cairo.Context(l.obraz); rysujFale(c, w, hh, H, sk, okres, y0, f, barwy); c.$dispose(); }
            else l.rysuj = (c, w, hh) => rysujFale(c, w, hh, H, 1, okres, y0, f, barwy), l.h = h;
            return l;
        });
        if (LEKKO) {
            const w = Math.ceil(W / sk), h = Math.ceil(H / sk);
            this._plotno = this._rysunek(this.aktor, w, h, c => { niebo(c, w, h, barwy); for (const l of this._warstwy) { c.setSourceSurface(l.obraz, -l.x / sk, (l.y0 + l.y) / sk); c.paint(); } }); this._plotno.set_scale(W / w, H / h);
        } else {
            this._rysunek(this.aktor, W, H, (c, w, h) => niebo(c, w, h, barwy));
            for (const l of this._warstwy) { l.s = this._rysunek(this.aktor, okres + W, l.h, l.rysuj); l.s.y = l.y0; }
        }
        rodzic.add_child(this.aktor);
        if (!(ruch === 'auto' ? NIERUCHOME : ruch === 'nie')) this.zegar = new Zegar(dt => this._krok(dt), LEKKO ? 66 : 33);
        this.aktor.connect('destroy', () => { this._stop(); this._warstwy.forEach(l => l.obraz?.finish()); this._warstwy = []; }); this._krok(0);
    }
    _rysunek(rodzic, w, h, rysuj) {
        const d = new St.DrawingArea({width: w, height: h}); d.connect('repaint', a => { const c = a.get_context(), [sw, sh] = a.get_surface_size(); rysuj(c, sw, sh); c.$dispose(); }); rodzic.add_child(d); return d;
    }
    _krok(dt) {
        if (this._t && (!this.aktor.mapped || this.pauza?.() || bezczynny())) return false;
        this._t += dt || .001;
        for (const l of this._warstwy) { l.x = ((l.x + l.v * dt) % l.okres + l.okres) % l.okres; l.y = 9 * Math.sin(this._t * .35 + l.f); if (l.s) { l.s.translation_x = -l.x; l.s.translation_y = l.y; } }
        this._plotno?.queue_repaint(); return true;
    }
    _stop() { this.zegar?.stop(); this.zegar = null; }
    zniszcz() { this._stop(); this.aktor.destroy(); }
}
export function barwyTapety(uri, ciemny) {
    const n = (uri ?? '').replace(/^.*\//, '').replace(/\.jpg$/, ''); return BARWY[n] ?? BARWY[ciemny ? '0-klasyczna-ciemna' : '0-klasyczna-jasna'];
}
export const jasneTlo = b => (b[0][0] * .3 + b[0][1] * .59 + b[0][2] * .11) > 150;
