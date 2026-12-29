"""Wlasne strony MistWeb (mist:start i strony bledow): zwykly HTML, bez niczego z internetu."""
import html, json
from tlumaczenia import _

CSS = '''
:root { color-scheme: light dark; --tlo: #f5f5f7; --kar: #ffffff; --tx: #1d1d1f; --sz: #6e6e73; --kr: rgba(0,0,0,.09); --p1: #ffffff; --p2: #dcdce0; --p3: #c4c4c9; }
@media (prefers-color-scheme: dark) { :root { --tlo: #1c1c1e; --kar: #2c2c2e; --tx: #f5f5f7; --sz: #98989d; --kr: rgba(255,255,255,.10); --p1: #3a3a3e; --p2: #2c2c30; --p3: #222225; } }
* { box-sizing: border-box; } html, body { height: 100%; margin: 0; } body { background: var(--tlo); color: var(--tx); font: 15px "Adwaita Sans", Inter, system-ui, sans-serif; display: flex; flex-direction: column; align-items: center; overflow-x: hidden; }
svg.fale { position: fixed; left: 0; bottom: 0; width: 100%; height: 38vh; z-index: -1; }
main { width: min(720px, 92vw); display: flex; flex-direction: column; align-items: center; padding-top: 13vh; }
#zegar { font-size: 74px; font-weight: 650; letter-spacing: -3px; line-height: 1; } #data { color: var(--sz); font-weight: 500; margin: 8px 0 30px; }
form { width: 100%; } input { width: 100%; height: 52px; border-radius: 26px; border: 1px solid var(--kr); background: var(--kar); color: var(--tx); font: inherit; font-size: 16px; padding: 0 24px; outline: none; box-shadow: 0 4px 18px rgba(0,0,0,.06); } input:focus { border-color: var(--tx); }
#kafle { display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 8px; width: 100%; margin-top: 34px; } #kafle a { display: flex; flex-direction: column; align-items: center; gap: 9px; padding: 14px 6px 11px; border-radius: 16px; color: inherit; text-decoration: none; font-size: 12.5px; font-weight: 500; } #kafle a:hover { background: var(--kr); }
#kafle .z { width: 52px; height: 52px; border-radius: 14px; background: var(--kar); border: 1px solid var(--kr); display: flex; align-items: center; justify-content: center; font-size: 21px; font-weight: 650; overflow: hidden; } #kafle img { width: 28px; height: 28px; } #kafle span { max-width: 96px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.blad { max-width: 560px; padding-top: 20vh; align-items: flex-start; } .blad h1 { font-size: 30px; letter-spacing: -.6px; margin: 0 0 10px; } .blad p { color: var(--sz); line-height: 1.55; margin: 0 0 12px; } .blad code { font: 12.5px monospace; color: var(--sz); word-break: break-all; } .guziki { display: flex; gap: 10px; margin-top: 14px; }
.guziki a { text-decoration: none; font-weight: 600; padding: 10px 24px; border-radius: 99px; background: var(--tx); color: var(--tlo); } .guziki a.drugi { background: var(--kr); color: var(--tx); }
'''
FALE = '<svg class="fale" viewBox="0 0 1440 380" preserveAspectRatio="none" aria-hidden="true"><path fill="var(--p1)" d="M0 150C260 60 470 220 760 150S1210 20 1440 110V380H0Z"/><path fill="var(--p2)" d="M0 240C300 160 520 300 820 230S1240 130 1440 210V380H0Z" opacity=".8"/><path fill="var(--p3)" d="M0 320C320 250 620 370 900 310S1280 250 1440 300V380H0Z" opacity=".7"/></svg>'
CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-m'; img-src mist:; form-action mist:"
def _strona(tytul, tresc): return f'<!doctype html><html lang="{html.escape(_("pl"))}"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{CSP}"><title>{html.escape(tytul)}</title><style>{CSS}</style>{FALE}{tresc}</html>'
def start(kafle, prywatne=False):
    if prywatne: return _strona(_('Okno prywatne'), f'<main class="blad"><h1>{html.escape(_("Okno prywatne"))}</h1><p>{html.escape(_("Historia, ciasteczka i dane stron znikną po zamknięciu tego okna. Pobrane pliki i zakładki zostaną. Strony, szkoła, praca i dostawca internetu nadal mogą widzieć, co odwiedzasz."))}</p><form action="mist:szukaj" style="margin-top:18px"><input name="q" autofocus autocomplete="off" placeholder="{html.escape(_("Szukaj albo wpisz adres"))}"></form></main>')
    d = json.dumps([{'u': u, 't': t} for u, t in kafle]).replace('<', '\\u003c')
    return _strona(_('Nowa karta'), f'''<main><div id="zegar"></div><div id="data"></div><form action="mist:szukaj"><input name="q" autofocus autocomplete="off" placeholder="{html.escape(_("Szukaj albo wpisz adres"))}"></form><div id="kafle"></div></main>
<script nonce="m">const z=()=>{{const n=new Date();zegar.textContent=n.toLocaleTimeString([], {{hour:'2-digit',minute:'2-digit'}});data.textContent=n.toLocaleDateString([], {{weekday:'long',day:'numeric',month:'long'}});}};z();setInterval(z,5000);
for(const k of {d}){{const a=document.createElement('a');a.href=k.u;a.title=k.u;const b=document.createElement('div');b.className='z';const i=new Image();i.src='mist:ikona?u='+encodeURIComponent(k.u);i.onerror=()=>{{b.textContent=(new URL(k.u).hostname.replace(/^www\\./,'')[0]||'?').toUpperCase();}};b.append(i);const s=document.createElement('span');s.textContent=k.t;a.append(b,s);kafle.append(a);}}</script>''')
def blad(tytul, opis, adres, szczegoly='', mimo=False):
    e = html.escape; g = f'<a href="{e(adres)}">{e(_("Spróbuj ponownie"))}</a>' if not mimo else f'<a href="mist:start">{e(_("Wróć w bezpieczne miejsce"))}</a><a class="drugi" href="mist:mimo">{e(_("Wejdź mimo to"))}</a>'
    return _strona(tytul, f'<main class="blad"><h1>{e(tytul)}</h1><p>{e(opis)}</p><p><code>{e(adres[:200])}</code></p>' + (f'<p><code>{e(szczegoly[:300])}</code></p>' if szczegoly else '') + f'<div class="guziki">{g}</div></main>')
