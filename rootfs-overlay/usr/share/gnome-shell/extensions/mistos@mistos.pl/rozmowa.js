// Rozmowa glosowa w nakladce i nad gra: serwer, kanal, osoby, kto mowi, odbieranie i rozlaczanie.
// Discord podaje to przez usluge pl.mistos.Rozmowy; dla innych komunikatorow widac, kto uzywa mikrofonu, a dzwonienie rozpoznajemy po powiadomieniu.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Slider} from 'resource:///org/gnome/shell/ui/slider.js';
import {getMixerControl} from 'resource:///org/gnome/shell/ui/status/volume.js';
import {T, SR, pudlo, napis, ikona, awatar, program, krotki, czyDiscord, komunikator, domyslnaPrzegladarka, skrot, KOMUNIKATORY} from './nakl_wspolne.js';
import {ruch, uruchom} from './ruch.js';

const N = 'pl.mistos.Rozmowy', S = '/pl/mistos/Rozmowy', PUSTY = {gotowe: false, powod: '', kanal: null, serwer: {}, osoby: [], lacze: {}, dzwoni: null};
const KONTO = GLib.build_filenamev([GLib.get_user_data_dir(), 'mistos', 'rozmowy', 'discord.json']);
const DZWONI = /dzwoni|przychodz\p{L}+ (połączen|rozmow)|rozpocz\p{L}+ (połączen|rozmow)|incoming (voice |video |audio )?call|is calling|started a call|calling you|appel entrant|eingehender anruf|llamada entrante|вхідний|входящий/iu;
const ODBIERZ = /odbierz|akceptuj|przyjmij|dołącz|accept|answer|join|annehmen|contestar|aceptar|répondre|прийняти|принять/i, ODRZUC = /odrzuć|odmów|decline|reject|dismiss|ablehnen|rechazar|refuser|відхилити|отклонить/i;
const ile = n => T(n === 1 ? '1 osoba' : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? `${n} osoby` : `${n} osób`, n === 1 ? '1 person' : `${n} people`);

export class Rozmowy {
    constructor(ust, nadgra) {
        this._ust = ust; this._nad = nadgra; this.stan = PUSTY; this._sluch = new Set(); this._obce = null; this._sys = Shell.AppSystem.get_default(); const b = Gio.DBus.session;
        this._sig = [b.signal_subscribe(null, N, 'Zmiana', S, null, 0, (_b, _n, _s, _i, _m, a) => this._nowy(a.deepUnpack()[0])), b.signal_subscribe(null, N, 'Mowi', S, null, 0, (_b, _n, _s, _i, _m, a) => { const [i, m] = a.deepUnpack(), o = this.stan.osoby.find(x => x.id === i); if (o) { o.mowi = m; this._sluch.forEach(f => f('mowi', o)); this._widzetMowi(o); } })];
        this._imie = Gio.bus_watch_name(Gio.BusType.SESSION, N, 0, null, () => { if (this.stan.gotowe) this._nowy(JSON.stringify(PUSTY)); });
        this._aid = this._sys.connect('app-state-changed', (_s, a) => { if (czyDiscord(a) && a.state === Shell.AppState.RUNNING) this.obudz(); });
        this._ek = [global.display.connect('in-fullscreen-changed', () => this._widzet()), global.display.connect('notify::focus-window', () => this._widzet())]; this._uk = ['nakladka-glos', 'nakladka-glos-rog'].map(k => ust.connect(`changed::${k}`, () => { this._zdejmij(); this._widzet(); }));
        const kl = (n, f) => Main.wm.addKeybinding(n, ust, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW | Shell.ActionMode.POPUP, f);
        kl('skrot-rozmowa', () => this.stan.dzwoni || this._obce ? this.odbierz() : this.poRozmowie?.()); kl('skrot-mikrofon', () => this.mikrofon()); kl('skrot-rozlacz', () => this.rozlacz()); kl('skrot-przegladarka', () => { this.przedOknem?.(); nadgra.przelacz(domyslnaPrzegladarka(ust), 'srodek'); }); kl('skrot-komunikator', () => { this.przedOknem?.(); nadgra.przelacz(this.program()); });
        const mt = Main.messageTray; this._zr = new Map(); const dod = z => { if (this._zr.has(z)) return; this._zr.set(z, [z.connect('notification-added', (_z, p) => this._powiadomienie(z, p)), z.connect('destroy', () => this._zr.delete(z))]); }; mt.getSources().forEach(dod); this._mt = mt.connect('source-added', (_t, z) => dod(z)); if (this.polaczony && this._sys.get_running().some(czyDiscord)) this.obudz();
    }
    zniszcz() {
        this._sig.forEach(i => Gio.DBus.session.signal_unsubscribe(i)); Gio.bus_unwatch_name(this._imie); this._sys.disconnect(this._aid); this._ek.forEach(i => global.display.disconnect(i)); this._uk.forEach(i => this._ust.disconnect(i)); for (const k of ['rozmowa', 'mikrofon', 'rozlacz', 'przegladarka', 'komunikator']) Main.wm.removeKeybinding(`skrot-${k}`);
        Main.messageTray.disconnect(this._mt); for (const [z, l] of this._zr) l.forEach(i => z.disconnect(i)); this._zr.clear(); this._zdejmij(); this._schowajDzwoni(true); this._dymek?.destroy(); this._dymek = null; if (this._dt) GLib.source_remove(this._dt); if (this._ot) GLib.source_remove(this._ot); this._dt = this._ot = 0;
    }
    // ------------------------------------------------ usluga
    get polaczony() { return GLib.file_test(KONTO, GLib.FileTest.EXISTS) || GLib.file_test('/usr/share/mistos/discord-aplikacja', GLib.FileTest.EXISTS); }
    wolaj(m, typ = null, w = [], po = null) { Gio.DBus.session.call(N, S, N, m, typ ? new GLib.Variant(typ, w) : null, null, 0, 6000, null, (b, r) => { try { const x = b.call_finish(r).deepUnpack(); po?.(x); } catch (e) { if (po) po(null); else console.log(`MistOS, rozmowy: ${e.message}`); } }); }
    obudz() { if (this.polaczony) this.wolaj('Stan', null, [], x => x && this._nowy(x[0])); }
    sluchaj(f) { this._sluch.add(f); return () => this._sluch.delete(f); }
    _nowy(t) { try { this.stan = {...PUSTY, ...JSON.parse(t)}; } catch { return; } if (this.stan.kanal?.id) this._ostatni = {id: this.stan.kanal.id, nazwa: this.stan.kanal.nazwa, serwer: this.stan.serwer.nazwa}; this._sluch.forEach(f => f('stan')); this._widzet(); this._pokazDzwoni(); }
    // ------------------------------------------------ dzialania
    // komunikator: ten, w ktorym trwa rozmowa, potem wybrany w Ustawieniach
    program() { if (this.stan.kanal) { const d = this._sys.get_running().find(czyDiscord); if (d) return d; } return komunikator(this._ust); }
    odbierz() {
        const o = this._obce;
        if (this.stan.dzwoni) { this.wolaj('Odbierz'); this.stan = {...this.stan, dzwoni: null}; this._schowajDzwoni(); return; }
        if (!o) return; this._obce = null; this._schowajDzwoni(); const a = o.powiad.actions?.find(x => ODBIERZ.test(x.label ?? '')); if (a) { a.activate?.(); return; }   // komunikator sam daje przycisk Odbierz
        this.przedOknem?.(); if (o.app) this._nad.przelacz(o.app, null, () => o.powiad.activate?.()); else o.powiad.activate?.();   // bez przycisku: okno rozmowy od razu nad gra
    }
    odrzuc() { const o = this._obce; if (this.stan.dzwoni) { this.wolaj('Odrzuc'); this.stan = {...this.stan, dzwoni: null}; } else if (o) { o.powiad.actions?.find(x => ODRZUC.test(x.label ?? ''))?.activate?.(); this._obce = null; } this._schowajDzwoni(); }
    get wRozmowie() { return this.stan.gotowe && !!this.stan.kanal; }
    get cicho() { return this.wRozmowie ? this.stan.wyciszony : getMixerControl().get_default_source()?.is_muted ?? false; }
    mikrofon(osd = true) {
        const c = !this.cicho; if (this.wRozmowie) { this.wolaj('Wycisz', '(b)', [c]); this.stan.wyciszony = c; } else { const x = getMixerControl().get_default_source(); if (!x) return; x.change_is_muted(c); }
        if (osd) Main.osdWindowManager.showAll(Gio.ThemedIcon.new(c ? 'microphone-disabled-symbolic' : 'microphone-sensitivity-high-symbolic'), c ? T('Mikrofon wyciszony', 'Microphone muted') : T('Mikrofon włączony', 'Microphone on'), null, null);
    }
    rozlacz() { if (this.wRozmowie) { this.wolaj('Rozlacz'); Main.osdWindowManager.showAll(Gio.ThemedIcon.new('call-stop-symbolic'), T('Rozłączono', 'Call ended'), null, null); } }
    // ------------------------------------------------ karta w nakladce
    karta(zamknij) {
        const k = pudlo('mist-nakl-panel mist-rozmowa', true, {reactive: true}); let odl = null, kto = new Map(), klucz = '', lista = false, czas = null;
        const guz = (ik, t, f, kl = '') => { const b = new St.Button({style_class: `mist-nakl-guzik mist-rozm-guzik ${kl}`, can_focus: true, accessible_name: t, x_expand: true}), h = pudlo('', true); h.add_child(ikona(ik, 20, {x_align: SR})); h.add_child(napis(t, 'mist-nakl-podpis', {x_align: SR})); b.set_child(h); b.connect('clicked', () => f(b)); b.ik = h.get_first_child(); return b; };
        const glowa = (av, t, o, dod = []) => { const h = pudlo('mist-rozm-glowa'), v = pudlo('', true, {x_expand: true, y_align: SR}); h.add_child(av); v.add_child(napis(t, 'mist-nakl-tytul')); const p = napis(o, 'mist-nakl-cichy'); v.add_child(p); h.add_child(v); dod.forEach(x => { x.x_expand = false; x.y_align = SR; h.add_child(x); }); k.add_child(h); return p; };
        const okno = () => { zamknij(); this._nad.przelacz(this.program()); };
        const buduj = () => {
            const s = this.stan; k.destroy_all_children(); kto.clear(); czas = null;
            if (this.wRozmowie) {
                const c = s.kanal, dm = c.typ === 'osoba' || c.typ === 'grupa', inni = s.osoby.filter(x => !x.ja); czas = glowa(awatar(dm ? inni[0]?.awatar : s.serwer.ikona, dm ? inni[0]?.nazwa : s.serwer.nazwa, 42, dm ? '' : 'kwadrat'), dm ? inni.map(x => x.nazwa).join(', ') || T('Rozmowa', 'Call') : c.nazwa, ''); opis();
                const w = pudlo('mist-rozm-osoby', true); for (const o of s.osoby.slice(0, 9)) { const r = this._osoba(o); w.add_child(r); kto.set(o.id, r); } if (s.osoby.length > 9) w.add_child(napis(T(`i jeszcze ${s.osoby.length - 9}`, `and ${s.osoby.length - 9} more`), 'mist-nakl-cichy')); k.add_child(w);
                const kan = pudlo('mist-rozm-kanaly', true, {visible: lista}); k.add_child(kan); if (lista) this._kanaly(kan);
                const g = pudlo('mist-rozm-guziki'); const mik = guz(s.wyciszony ? 'microphone-disabled-symbolic' : 'microphone-sensitivity-high-symbolic', s.wyciszony ? T('Wyciszony', 'Muted') : T('Mikrofon', 'Mic'), () => this.mikrofon(false)), sl = guz(s.gluchy ? 'audio-volume-muted-symbolic' : 'audio-headphones-symbolic', s.gluchy ? T('Nie słyszę', 'Deafened') : T('Dźwięk', 'Sound'), () => this.wolaj('Ogluchnij', '(b)', [!s.gluchy]));
                if (s.wyciszony) mik.add_style_pseudo_class('checked'); if (s.gluchy) sl.add_style_pseudo_class('checked'); g.add_child(mik); g.add_child(sl); if (!dm) { const b = guz('view-list-symbolic', T('Kanały', 'Channels'), () => { lista = !lista; buduj(); }); if (lista) b.add_style_pseudo_class('checked'); g.add_child(b); } g.add_child(guz('chat-symbolic', T('Czat', 'Chat'), okno)); g.add_child(guz('call-stop-symbolic', T('Rozłącz', 'Leave'), () => this.rozlacz(), 'czerwony')); k.add_child(g); return;
            }
            const a = this.program(), dis = a && czyDiscord(a), obce = this._nagrywaja();
            if (obce.length) for (const [n, app, st] of obce) { const b = guz(st.is_muted ? 'microphone-disabled-symbolic' : 'microphone-sensitivity-high-symbolic', st.is_muted ? T('Wyciszony', 'Muted') : T('Mikrofon', 'Mic'), () => { st.change_is_muted(!st.is_muted); GLib.timeout_add(GLib.PRIORITY_DEFAULT, 150, () => { if (k.get_stage()) buduj(); return GLib.SOURCE_REMOVE; }); }); if (st.is_muted) b.add_style_pseudo_class('checked'); const ic = app ? app.create_icon_texture(38) : ikona('audio-input-microphone-symbolic', 30); ic.y_align = SR; glowa(ic, n, T('używa mikrofonu', 'is using the microphone'), [b, ...(app ? [guz('chat-symbolic', T('Otwórz', 'Open'), () => { zamknij(); this._nad.przelacz(app); })] : [])]); }
            else { const ic = a ? a.create_icon_texture(38) : ikona('call-start-symbolic', 30); ic.y_align = SR; const o = this._ostatni, b = []; if (s.gotowe && o) b.push(guz('call-start-symbolic', T('Wróć', 'Rejoin'), () => this.wolaj('Dolacz', '(s)', [o.id]))); if (a) b.push(guz('chat-symbolic', T('Otwórz', 'Open'), okno)); glowa(ic, a ? a.get_name() : T('Brak komunikatora', 'No chat app'), s.gotowe && o ? T(`Ostatnio: ${o.nazwa || 'rozmowa'}${o.serwer ? ` · ${o.serwer}` : ''}`, `Last: ${o.nazwa || 'call'}${o.serwer ? ` · ${o.serwer}` : ''}`) : a ? T('Nie jesteś w rozmowie', 'You are not in a call') : T('Zainstaluj np. Discord w MistStore', 'Install one, e.g. Discord, from MistStore'), b); }
            if (dis && !s.gotowe) { const b = new St.Button({style_class: 'mist-rozm-polacz', can_focus: true, label: this.polaczony ? { 'brak-discorda': T('Uruchom Discord, żeby zobaczyć rozmowę', 'Start Discord to see the call') }[s.powod] ?? T('Dokończ łączenie z Discordem', 'Finish connecting Discord') : T('Połącz Discorda: kanał, osoby i odbieranie tutaj', 'Connect Discord: channel, people and answering here')}); b.connect('clicked', () => { zamknij(); if (this.polaczony && s.powod === 'brak-discorda') this._nad.przelacz(a); else uruchom('mistos-ustawienia', 'wydajnosc:rozmowy'); }); k.add_child(b); }
        };
        const opis = () => { const s = this.stan; if (!czas || !s.kanal) return; const t = Math.max(0, Math.round(Date.now() / 1000 - s.kanal.od)), g = Math.floor(t / 3600), cz = `${g ? `${g}:` : ''}${g ? String(Math.floor(t / 60) % 60).padStart(2, '0') : Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`; czas.text = [s.serwer.nazwa, ile(s.osoby.length) + (s.kanal.limit ? ` / ${s.kanal.limit}` : ''), s.lacze.ping ? `${s.lacze.ping} ms` : '', cz].filter(x => x).join('  ·  '); };
        const nowy = (co, o) => { if (co === 'mowi') { kto.get(o.id)?.maluj(o); return; } const s = this.stan, n = JSON.stringify([s.gotowe, s.powod, s.kanal?.id, s.serwer, s.wyciszony, s.gluchy, s.osoby.map(x => [x.id, x.nazwa, x.awatar, x.bez_mikrofonu, x.bez_dzwieku, x.uciszony])]); if (n !== klucz) { klucz = n; buduj(); } };
        nowy('stan'); odl = this.sluchaj(nowy); const tik = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 1, () => { opis(); return GLib.SOURCE_CONTINUE; }); k.connect('destroy', () => { odl(); GLib.source_remove(tik); }); this.obudz(); return k;
    }
    _osoba(o) {
        const r = pudlo('mist-rozm-osoba', false, {reactive: true}), a = awatar(o.awatar, o.nazwa, 34, 'glosnik'), n = napis(o.nazwa + (o.ja ? T('  (Ty)', '  (you)') : ''), 'mist-nakl-nazwa', {x_expand: true}); r.add_child(a); r.add_child(n);
        if (o.bez_dzwieku) r.add_child(ikona('audio-volume-muted-symbolic', 15, {opacity: 150})); if (o.bez_mikrofonu) r.add_child(ikona('microphone-disabled-symbolic', 15, {opacity: 150}));
        if (!o.ja) { const sl = new Slider(Math.min(1, (o.glosnosc ?? 100) / 200)); sl.x_expand = false; sl.width = 110; sl.y_align = SR; sl.accessible_name = T(`Głośność: ${o.nazwa}`, `Volume: ${o.nazwa}`); let t = 0; sl.connect('notify::value', () => { if (t) GLib.source_remove(t); t = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 120, () => { t = 0; o.glosnosc = Math.round(sl.value * 200); this.wolaj('Glosnosc', '(su)', [o.id, o.glosnosc]); return GLib.SOURCE_REMOVE; }); }); sl.connect('destroy', () => { if (t) GLib.source_remove(t); }); r.add_child(sl); const m = new St.Button({style_class: 'mist-nakl-cisz', can_focus: true, y_align: SR, accessible_name: T('Ucisz tę osobę', 'Mute this person'), child: ikona(o.uciszony ? 'audio-volume-muted-symbolic' : 'audio-volume-high-symbolic', 16)}); m.connect('clicked', () => this.wolaj('WyciszOsobe', '(sb)', [o.id, !o.uciszony])); r.add_child(m); }
        r.maluj = x => { a[x.mowi ? 'add_style_class_name' : 'remove_style_class_name']('mowi'); n[x.mowi ? 'add_style_class_name' : 'remove_style_class_name']('mowi'); }; r.maluj(o); return r;
    }
    _kanaly(w) { this.wolaj('Kanaly', null, [], x => { if (!x || !w.get_stage()) return; for (const c of JSON.parse(x[0]).slice(0, 12)) { const tu = c.id === this.stan.kanal?.id, b = new St.Button({style_class: 'mist-rozm-kanal', can_focus: true}), h = pudlo(''); h.add_child(ikona('audio-volume-high-symbolic', 14)); h.add_child(napis(c.nazwa, '', {x_expand: true})); if (tu) { b.add_style_pseudo_class('checked'); h.add_child(napis(T('tutaj', 'here'), '')); } b.set_child(h); b.connect('clicked', () => !tu && this.wolaj('Dolacz', '(s)', [c.id])); w.add_child(b); } }); }
    // programy, ktore wlasnie nagrywaja mikrofon: [nazwa, program, strumien]
    _nagrywaja() { const w = []; for (const s of getMixerControl().get_source_outputs?.() ?? []) { const id = s.get_application_id?.() ?? ''; if (/pavucontrol|gnome.*settings|org\.PulseAudio|Screencast|gjs|mistos/i.test(`${id} ${s.name}`)) continue; const app = program(id) ?? this._sys.get_running().find(a => a.get_name() === s.name || krotki(a).toLowerCase().includes((s.name ?? '~').toLowerCase().split(' ')[0])); w.push([app?.get_name() ?? s.name ?? T('Program', 'App'), app, s]); } return w.slice(0, 2); }
    // ------------------------------------------------ osoby nad gra
    _widzet() {
        const jak = this._ust.get_string('nakladka-glos'), m = Main.layoutManager.primaryMonitor, chce = jak !== 'nie' && this.wRozmowie && m?.inFullscreen && !this.ukryjWidzet; if (!chce) { this._zdejmij(); return; }
        const klucz = JSON.stringify(this.stan.osoby.map(o => [o.id, o.nazwa, o.awatar, o.bez_mikrofonu, o.bez_dzwieku])); if (this._wid && this._wk === klucz) return; this._zdejmij(); this._wk = klucz; const rog = this._ust.get_string('nakladka-glos-rog'), prawo = rog.startsWith('prawa');
        const w = this._wid = pudlo('mist-glosy', true); this._wo = new Map();
        for (const o of this.stan.osoby.slice(0, 10)) { const r = pudlo('mist-glos', false, {x_align: prawo ? Clutter.ActorAlign.END : Clutter.ActorAlign.START}), a = awatar(o.awatar, o.nazwa, 28, 'glosnik'), n = napis(o.nazwa, 'mist-glos-nazwa'), cz = [a, n]; if (o.bez_dzwieku) cz.push(ikona('audio-volume-muted-symbolic', 13)); else if (o.bez_mikrofonu) cz.push(ikona('microphone-disabled-symbolic', 13)); if (prawo) cz.reverse(); cz.forEach(x => r.add_child(x)); r.av = a; w.add_child(r); this._wo.set(o.id, r); this._widzetMowi(o); }
        Main.layoutManager.addTopChrome(w, {trackFullscreen: false}); w.reactive = false; const poz = () => { if (!this._wid) return; const mm = Main.layoutManager.primaryMonitor; w.set_position(prawo ? mm.x + mm.width - w.width - 14 : mm.x + 14, rog.endsWith('dol') ? mm.y + mm.height - w.height - 20 : mm.y + (rog === 'prawa-gora' && this._ust.get_boolean('nakladka-licznik') ? 62 : 16)); }; w.connect('notify::width', poz); w.connect('notify::height', poz); poz();
    }
    _widzetMowi(o) { const r = this._wo?.get(o.id); if (!r) return; r.av[o.mowi ? 'add_style_class_name' : 'remove_style_class_name']('mowi'); if (this._ust.get_string('nakladka-glos') === 'mowiacy') r.visible = o.mowi; else r.opacity = o.mowi ? 255 : 150; }
    _zdejmij() { this._wid?.destroy(); this._wid = null; this._wo = null; this._wk = null; }
    odswiezWidzet() { this._widzet(); }
    // ------------------------------------------------ ktos dzwoni i wiadomosci
    _powiadomienie(z, p) {
        const app = z.app ?? z._app ?? this._sys.get_running().find(a => a.get_name() === z.title), id = krotki(app); if (!KOMUNIKATORY.includes(id) && !czyDiscord(app)) return; const t = `${p.title ?? ''} ${p.body ?? ''}`;
        if (DZWONI.test(t)) { if (this._ust.get_boolean('nakladka-dzwoni') && !this.stan.dzwoni) { const o = this._obce = {powiad: p, app, kto: p.title || app.get_name(), program: app.get_name(), ikona: p.gicon}; p.connect('destroy', () => { if (this._obce === o) { this._obce = null; this._pokazDzwoni(); } }); if (this._ot) GLib.source_remove(this._ot); this._ot = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 35, () => { this._ot = 0; if (this._obce === o) { this._obce = null; this._pokazDzwoni(); } return GLib.SOURCE_REMOVE; }); this._pokazDzwoni(); } return; }
        if (this._ust.get_boolean('nakladka-wiadomosci') && Main.layoutManager.primaryMonitor?.inFullscreen && !this._nad.okno && new Gio.Settings({schema_id: 'org.gnome.desktop.notifications'}).get_boolean('show-banners')) this._wiadomosc(app, p);
    }
    _wiadomosc(app, p) {
        this._dymek?.destroy(); if (this._dt) GLib.source_remove(this._dt); const m = Main.layoutManager.primaryMonitor, w = this._dymek = pudlo('mist-nakl-panel mist-dymek'), v = pudlo('', true, {x_expand: true, y_align: SR}), ic = p.gicon ? new St.Icon({gicon: p.gicon, icon_size: 36}) : app.create_icon_texture(36); ic.y_align = SR; w.add_child(ic); v.add_child(napis(p.title ?? app.get_name(), 'mist-nakl-nazwa')); if (p.body) v.add_child(napis(String(p.body).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').slice(0, 140), 'mist-nakl-cichy')); v.add_child(napis(T(`${skrot(this._ust, 'skrot-komunikator')}: odpowiedz`, `${skrot(this._ust, 'skrot-komunikator')}: reply`), 'mist-dymek-skrot')); w.add_child(v);
        Main.layoutManager.addTopChrome(w, {trackFullscreen: false}); w.reactive = false; const [, sz] = w.get_preferred_width(-1), [, wy] = w.get_preferred_height(sz); w.set_position(m.x + m.width - sz - 18, m.y + m.height - wy - 22); w.opacity = 0; w.translation_y = 12; w.ease({opacity: 255, translation_y: 0, duration: ruch() ? 180 : 0, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        this._dt = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 6, () => { this._dt = 0; w.ease({opacity: 0, duration: ruch() ? 220 : 0, mode: Clutter.AnimationMode.EASE_OUT_QUAD, onStopped: () => { w.destroy(); if (this._dymek === w) this._dymek = null; }}); return GLib.SOURCE_REMOVE; }); w.connect('destroy', () => { if (this._dymek === w) this._dymek = null; });
    }
    _pokazDzwoni() {
        const d = this._ust.get_boolean('nakladka-dzwoni') ? this.stan.dzwoni ?? this._obce : null; if (!d) { this._schowajDzwoni(); return; } const klucz = `${d.kto}${d.kanal ?? ''}`; if (this._dz && this._dzk === klucz) { d.awatar && this._dz.av?.ustaw?.(d.awatar, d.kto); return; } this._schowajDzwoni(true); this._dzk = klucz; const m = Main.layoutManager.primaryMonitor; if (!m) return;
        const w = this._dz = pudlo('mist-nakl-panel mist-dzwoni', false, {reactive: true}), v = pudlo('', true, {x_expand: true, y_align: SR}); w.av = d.ikona ? new St.Icon({gicon: d.ikona, icon_size: 48, y_align: SR}) : awatar(d.awatar, d.kto, 48, 'dzwoni'); w.add_child(w.av); v.add_child(napis(d.kto, 'mist-nakl-tytul')); v.add_child(napis(T(`dzwoni · ${d.program}`, `is calling · ${d.program}`), 'mist-nakl-cichy')); w.add_child(v);
        const g = (kl, ik, t, f) => { const b = new St.Button({style_class: `mist-dzwoni-guzik ${kl}`, can_focus: true, y_align: SR}), h = pudlo(''); h.add_child(ikona(ik, 18)); h.add_child(napis(t, '')); b.set_child(h); b.connect('clicked', f); w.add_child(b); }; g('zielony', 'call-start-symbolic', `${T('Odbierz', 'Answer')}  (${skrot(this._ust, 'skrot-rozmowa')})`, () => this.odbierz()); g('czerwony', 'call-stop-symbolic', this._obce?.powiad.actions?.some(x => ODRZUC.test(x.label ?? '')) && !this.stan.dzwoni ? T('Odrzuć', 'Decline') : T('Nie teraz', 'Not now'), () => this.odrzuc());
        Main.layoutManager.addTopChrome(w, {trackFullscreen: false}); const [, sz] = w.get_preferred_width(-1); w.set_position(Math.round(m.x + (m.width - sz) / 2), m.y + 28); w.opacity = 0; w.translation_y = -24; w.ease({opacity: 255, translation_y: 0, duration: ruch() ? 240 : 0, mode: Clutter.AnimationMode.EASE_OUT_CUBIC});
    }
    _schowajDzwoni(odRazu = false) { const w = this._dz; this._dz = null; this._dzk = null; if (!w) return; if (odRazu || !ruch()) w.destroy(); else w.ease({opacity: 0, translation_y: -16, duration: 160, mode: Clutter.AnimationMode.EASE_OUT_QUAD, onStopped: () => w.destroy()}); }
}
