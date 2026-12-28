// Licznik uzycia sieci: raz na kilka minut dopisuje, ile pobrano i wyslano danego dnia. Zostaje tylko na tym komputerze (Ustawienia > Siec > Uzycie danych).
import GLib from 'gi://GLib';

const PLIK = GLib.build_filenamev([GLib.get_user_data_dir(), 'mistos', 'uzycie-sieci.json']);
const czytaj = p => { try { return new TextDecoder().decode(GLib.file_get_contents(p)[1]); } catch { return ''; } };
function licznik() {
    const r = [0, 0];
    for (const l of czytaj('/proc/net/dev').split('\n').slice(2)) {
        const m = l.match(/^\s*([^:]+):\s*(.+)$/); if (!m || !GLib.file_test(`/sys/class/net/${m[1]}/device`, GLib.FileTest.EXISTS)) continue;   // tylko prawdziwe karty: bez petli i mostow
        const x = m[2].trim().split(/\s+/).map(Number); r[0] += x[0]; r[1] += x[8];
    }
    return r;
}
export class DaneSieci {
    constructor() { this._ost = licznik(); this._id = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 300, () => { this.zapisz(); return GLib.SOURCE_CONTINUE; }); }
    zapisz() {
        const n = licznik(), d = n.map((v, i) => v >= this._ost[i] ? v - this._ost[i] : v); this._ost = n; if (d[0] + d[1] < 1000) return;   // licznik karty zeruje sie po jej wylaczeniu
        let w = {}; try { w = JSON.parse(czytaj(PLIK) || '{}'); } catch { /* uszkodzony plik zaczynamy od nowa */ }
        const dz = GLib.DateTime.new_now_local().format('%Y-%m-%d'), p = w[dz] ?? [0, 0]; w[dz] = [p[0] + d[0], p[1] + d[1]];
        for (const k of Object.keys(w).sort().slice(0, -60)) delete w[k];
        try { GLib.mkdir_with_parents(GLib.path_get_dirname(PLIK), 0o700); GLib.file_set_contents(PLIK, JSON.stringify(w)); } catch (e) { console.log(`MistOS: ${e.message}`); }
    }
    zniszcz() { GLib.source_remove(this._id); this.zapisz(); }
}
