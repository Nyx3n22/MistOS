// Animowane tlo MistOS: lekkie elementy poruszane 20 razy na sekunde nad tapeta, pod ikonami i oknami.
// Zatrzymuje sie, gdy tapety nie widac (okno na caly ekran) albo ekran jest zablokowany, wiec nie obciaza gier ani baterii.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ZywaTapeta, Zegar, barwyTapety} from 'file:///usr/share/gnome-shell/extensions/mistos-haslo@mistos.pl/fale.js';   // te same fale co na ekranie hasla

// bez karty graficznej (np. maszyna wirtualna) mniej elementow, a Zegar sam dobiera liczbe klatek do tego, ile one kosztuja
const LEKKO = global.backend?.is_rendering_hardware_accelerated?.() === false;
const KROK = LEKKO ? 80 : 50;   // ms
const los = (a, b) => a + Math.random() * (b - a);
// kazdy rodzaj: ile elementow na ekran 1920x1080, rysunki, poczatek (e, w, h, start) i ruch (e, w, h, dt w sekundach); e = {x, y, r, o, ...}
const RODZAJE = {
    gwiazdy: {ile: 70, pliki: ['gwiazda'],
        nowy: (e, w, h) => Object.assign(e, {x: los(0, w), y: h * Math.random() ** 1.6 * .75, r: los(5, 16), f: los(0, 6.3), v: los(.5, 2.2)}),
        ruch: (e, w, h, dt) => { e.f += e.v * dt; e.o = 130 + 120 * Math.sin(e.f); }},
    swietliki: {ile: 44, pliki: ['swietlik'],
        nowy: (e, w, h) => Object.assign(e, {x: los(0, w), y: los(h * .3, h), r: los(18, 46), f: los(0, 6.3), k: los(0, 6.3), v: los(.7, 1.6)}),
        ruch: (e, w, h, dt) => { e.f += e.v * dt; e.k += los(-1.6, 1.6) * dt; e.x += Math.cos(e.k) * 22 * dt; e.y += Math.sin(e.k) * 16 * dt; e.o = Math.max(0, 230 * Math.sin(e.f)); if (e.x < -40 || e.x > w + 40 || e.y < h * .2 || e.y > h + 40) RODZAJE.swietliki.nowy(e, w, h); }},
    snieg: {ile: 90, pliki: ['platek'],
        nowy: (e, w, h, start) => Object.assign(e, {x: los(0, w), y: start ? los(0, h) : -20, r: los(4, 14), f: los(0, 6.3), o: los(120, 240)}),
        ruch: (e, w, h, dt) => { e.f += dt; e.y += (18 + e.r * 6) * dt; e.x += Math.sin(e.f) * 16 * dt; if (e.y > h) RODZAJE.snieg.nowy(e, w, h); }},
    deszcz: {ile: 80, pliki: ['smuga'],
        nowy: (e, w, h, start) => Object.assign(e, {x: los(0, w), y: start ? los(0, h) : -70, r: los(34, 66), v: los(650, 1050), o: los(60, 170)}),
        ruch: (e, w, h, dt) => { e.y += e.v * dt; if (e.y > h) RODZAJE.deszcz.nowy(e, w, h); }},
    mgla: {ile: 9, pliki: ['mgla'], wolno: 2,
        nowy: (e, w, h, start) => Object.assign(e, {x: start ? los(-w * .3, w) : -w * .6, y: los(h * .35, h * .85), r: w * los(.35, .6), sy: .32, v: los(9, 26), o: los(150, 255)}),
        ruch: (e, w, h, dt) => { e.x += e.v * dt; if (e.x > w) RODZAJE.mgla.nowy(e, w, h); }},
    babelki: {ile: 36, pliki: ['babelek'],
        nowy: (e, w, h, start) => Object.assign(e, {x: los(0, w), y: start ? los(0, h) : h + 10, r: los(10, 44), f: los(0, 6.3), o: los(110, 230)}),
        ruch: (e, w, h, dt) => { e.f += 1.4 * dt; e.y -= (14 + 700 / (e.r + 12)) * dt; e.x += Math.sin(e.f) * 14 * dt; if (e.y < -50) RODZAJE.babelki.nowy(e, w, h); }},
    iskry: {ile: 46, pliki: ['iskra'],
        nowy: (e, w, h, start) => Object.assign(e, {x: los(0, w), y: start ? los(h * .3, h) : h + 5, r: los(5, 18), f: los(0, 6.3), v: los(35, 110)}),
        ruch: (e, w, h, dt) => { e.f += 3 * dt; e.y -= e.v * dt; e.x += Math.sin(e.f) * 24 * dt; e.o = Math.max(0, Math.min(1, (e.y - h * .15) / (h * .5))) * (190 + 60 * Math.sin(e.f * 2.3)); if (e.o <= 0) RODZAJE.iskry.nowy(e, w, h); }},
    liscie: {ile: 24, pliki: ['lisc0', 'lisc1', 'lisc2'],
        nowy: (e, w, h, start) => Object.assign(e, {x: los(-w * .1, w), y: start ? los(-20, h) : -40, r: los(16, 34), f: los(0, 6.3), a: los(0, 360), va: los(-90, 90), v: los(26, 60), o: los(180, 250)}),
        ruch: (e, w, h, dt) => { e.f += 1.3 * dt; e.a += e.va * dt; e.y += e.v * dt; e.x += (16 + Math.sin(e.f) * 44) * dt; if (e.y > h) RODZAJE.liscie.nowy(e, w, h); }},
};

export class AnimowaneTlo {
    constructor(katalog, ustawienia) {
        this.katalog = katalog; this.u = ustawienia; this.warstwy = []; this.licznik = 0;
        this.uid = ['animowane-tlo', 'animowane-ile', 'animowane-tempo'].map(k => ustawienia.connect(`changed::${k}`, () => this.zbuduj()));
        this.mid = Main.layoutManager.connect('monitors-changed', () => this.zbuduj());
        this.obraz = new Gio.Settings({schema_id: 'org.gnome.desktop.background'}); this.wyg = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        const fale = () => { if (this.u.get_string('animowane-tlo') === 'krajobraz') this.zbuduj(); };
        this.oid = ['picture-uri', 'picture-uri-dark'].map(k => this.obraz.connect(`changed::${k}`, fale)); this.wid = this.wyg.connect('changed::color-scheme', fale);
        this.zbuduj();
    }
    // plynace fale w kolorach tapety, zamiast nieruchomego obrazu
    krajobraz() {
        const ciemny = this.wyg.get_string('color-scheme') === 'prefer-dark', grupa = Main.layoutManager._backgroundGroup;
        const barwy = barwyTapety(this.obraz.get_string(ciemny ? 'picture-uri-dark' : 'picture-uri'), ciemny);
        this.fale = Main.layoutManager.monitors.map((m, nr) => { const f = new ZywaTapeta(grupa, m, barwy, 2.6 * this.tempo, 'tak'); f.pauza = () => { if (!this.widac(nr)) return true; if (LEKKO && f.zegar) f.zegar.wolniej = this.okna(nr) ? 2.5 : 1; return false; }; return f; });
        const spod = a => { if (!this.fale.some(f => f.aktor === a)) a.hide(); }; grupa.get_children().forEach(spod);   // fale zakrywaja tapete w calosci, wiec nie ma po co jej rysowac
        // powloka dokłada zwykla tapete od nowa po zmianie ustawien; fale maja zostac nad nia
        this.gid = grupa.connect('child-added', (_g, a) => { if (!this.fale.some(f => f.aktor === a)) { spod(a); for (const f of this.fale) grupa.set_child_above_sibling(f.aktor, null); } });
    }
    zbuduj() {
        this.wyczysc();
        if (this.u.get_string('animowane-tlo') === 'krajobraz') { this.krajobraz(); return; }
        this.rodzaj = RODZAJE[this.u.get_string('animowane-tlo')];
        if (!this.rodzaj) return;
        const R = this.rodzaj, ile = this.u.get_int('animowane-ile') / (LEKKO ? 150 : 100);
        const ikony = R.pliki.map(p => Gio.FileIcon.new(this.katalog.get_child('tlo').get_child(`${p}.svg`)));
        Main.layoutManager.monitors.forEach((m, nr) => {
            const w = new Clutter.Actor({x: m.x, y: m.y, width: m.width, height: m.height, clip_to_allocation: true, reactive: false, opacity: 0, layout_manager: new Clutter.FixedLayout()});
            const n = Math.max(3, Math.round(R.ile * ile * Math.max(.8, Math.min(1.6, m.width * m.height / 2073600)))), elementy = [];
            for (let i = 0; i < n; i++) {
                const e = {o: 200, a: 0}; R.nowy(e, m.width, m.height, true);
                e.bok = Math.max(8, Math.round(e.r)); e.aktor = new St.Icon({gicon: ikony[i % ikony.length], icon_size: Math.min(256, e.bok), width: e.bok, height: e.bok});
                if (e.bok > 256) { e.aktor.set_size(256, 256); e.skala = e.bok / 256; e.aktor.set_scale(e.skala, e.skala * (e.sy ?? 1)); } else e.aktor.set_pivot_point(.5, .5);
                w.add_child(e.aktor); elementy.push(e);
            }
            Main.layoutManager._backgroundGroup.add_child(w); w.ease({opacity: 255, duration: 1200, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
            this.warstwy.push({w, elementy, m, nr});
        });
        this.zegar = new Zegar(dt => { if (LEKKO) this.zegar.wolniej = this.warstwy.some(l => l.aktywna && this.okna(l.nr)) ? 2 : 1; return this.krok(Math.min(dt, .25) * this.tempo); }, KROK * (R.wolno ?? 1), {udzial: .08, max: 250});
        this.krok(0, true);
    }
    // czy na tym monitorze widac tapete; ikony pulpitu to tez okno na caly ekran, ale przezroczyste
    get tempo() { return this.u.get_int('animowane-tempo') / 100; }
    okna(nr) { return global.workspace_manager.get_active_workspace().list_windows().some(o => o.get_monitor() === nr && !o.minimized && !o.skip_taskbar && !/^Desktop Icons \d/.test(o.title ?? '')); }
    widac(nr) {
        if (Main.sessionMode.isLocked || Main.overview.visible) return false;
        return !global.workspace_manager.get_active_workspace().list_windows().some(o => o.get_monitor() === nr && !o.minimized && !o.skip_taskbar && !/^Desktop Icons \d/.test(o.title ?? '') && (o.is_fullscreen() || o.is_maximized?.()));
    }
    krok(dt, zawsze = false) {
        if (this.licznik++ % 10 === 0 || zawsze) {
            const grupa = Main.layoutManager._backgroundGroup;
            for (const l of this.warstwy) { l.aktywna = this.widac(l.nr); if (grupa.get_last_child()?.get_parent() && !this.warstwy.some(x => x.w === grupa.get_last_child())) grupa.set_child_above_sibling(l.w, null); }
        }
        let ruszone = false;
        for (const l of this.warstwy) {
            if (!l.aktywna && !zawsze) continue;
            ruszone = true;
            for (const e of l.elementy) {
                this.rodzaj.ruch(e, l.m.width, l.m.height, dt);
                e.aktor.set_position(Math.round(e.x), Math.round(e.y));
                const o = Math.max(0, Math.min(255, Math.round(e.o))); if (e.aktor.opacity !== o) e.aktor.opacity = o;
                if (e.va) e.aktor.rotation_angle_z = e.a;
            }
        }
        return ruszone;
    }
    wyczysc() { if (this.gid) { Main.layoutManager._backgroundGroup.disconnect(this.gid); Main.layoutManager._backgroundGroup.get_children().forEach(a => a.show()); } this.gid = 0; for (const f of this.fale ?? []) f.zniszcz(); this.fale = []; this.zegar?.stop(); this.zegar = null; for (const l of this.warstwy) l.w.destroy(); this.warstwy = []; }
    zniszcz() { this.wyczysc(); this.uid.forEach(i => this.u.disconnect(i)); this.oid.forEach(i => this.obraz.disconnect(i)); this.wyg.disconnect(this.wid); Main.layoutManager.disconnect(this.mid); }
}
