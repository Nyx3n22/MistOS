"""Dane przegladarki MistWeb: historia, zakladki, ustawienia stron i lista blokowania reklam. Bez okien."""
import json, os, re, sqlite3, time, urllib.parse
from gi.repository import GLib

KAT = os.path.join(GLib.get_user_data_dir(), 'mistos', 'web'); PAMIEC = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'web'); PLIK = os.path.join(GLib.get_user_config_dir(), 'mistos', 'web.json')
WYSZUKIWARKI = {'google': ('Google', 'https://www.google.com/search?q={}'), 'duckduckgo': ('DuckDuckGo', 'https://duckduckgo.com/?q={}'), 'bing': ('Bing', 'https://www.bing.com/search?q={}'), 'brave': ('Brave Search', 'https://search.brave.com/search?q={}'), 'ecosia': ('Ecosia', 'https://www.ecosia.org/search?q={}'), 'startpage': ('Startpage', 'https://www.startpage.com/do/search?q={}')}
DOMYSLNE = {'wyszukiwarka': 'google', 'reklamy': True, 'przywracaj': False, 'pasek-zakladek': False, 'sledzenie': True, 'pobrane': '', 'pytaj-gdzie': False, 'domyslna-pytano': False, 'karty': []}

class Ustawienia(dict):
    def __init__(self):
        super().__init__(DOMYSLNE)
        try: self.update({k: v for k, v in json.load(open(PLIK, encoding='utf-8')).items() if k in DOMYSLNE and isinstance(v, type(DOMYSLNE[k]))})
        except (OSError, ValueError, AttributeError): pass
    def zapisz(self, **k):
        self.update(k); os.makedirs(os.path.dirname(PLIK), exist_ok=True)
        with open(PLIK + '.nowy', 'w', encoding='utf-8') as f: json.dump(self, f, ensure_ascii=False, indent=1)
        os.replace(PLIK + '.nowy', PLIK)

def host(u):
    try: return (urllib.parse.urlsplit(u).hostname or '').removeprefix('www.')
    except ValueError: return ''
def adres(t, szukarka='google'):
    """To, co wpisano w pasku -> adres strony albo wyszukiwanie."""
    t = t.strip()
    if re.match(r'^(https?|file|mist|about|data|view-source):', t, re.I): return t
    if t.startswith('/') and os.path.exists(t): return GLib.filename_to_uri(t)
    if ' ' not in t and re.match(r'^(localhost|\d{1,3}(\.\d{1,3}){3}|\[[0-9a-f:]+\])(:\d+)?(/|$|\?)', t, re.I): return 'http://' + t
    if ' ' not in t and re.match(r'^[^\s/?#]+\.[a-z\u00a1-\uffff]{2,}(:\d+)?([/?#].*)?$', t, re.I): return 'https://' + t
    return WYSZUKIWARKI.get(szukarka, WYSZUKIWARKI['google'])[1].format(urllib.parse.quote_plus(t))

class Baza:
    def __init__(self):
        os.makedirs(KAT, mode=0o700, exist_ok=True); self.b = sqlite3.connect(os.path.join(KAT, 'dane.db'))
        self.b.executescript('create table if not exists historia(url primary key, tytul, ile, ost); create table if not exists zakladki(url primary key, tytul, kolej); create table if not exists strony(host primary key, dane); create index if not exists h_ost on historia(ost)'); self.b.commit()
    def odwiedzono(self, url, tytul):
        if not url.startswith(('http://', 'https://')): return
        self.b.execute('insert into historia values(?,?,1,?) on conflict(url) do update set ile=ile+1, ost=excluded.ost, tytul=coalesce(nullif(excluded.tytul,""),tytul)'.replace('""', "''"), (url, tytul or '', time.time())); self.b.commit()
    def tytul(self, url, tytul): self.b.execute('update historia set tytul=? where url=?', (tytul, url)); self.b.commit()
    def historia(self, q='', ile=300):
        s = q.split(); w = ' and '.join(['(url like ? or tytul like ?)'] * len(s)) or '1'; return self.b.execute(f'select url, tytul, ost from historia where {w} order by ost desc limit ?', [x for k in s for x in (f'%{k}%',) * 2] + [ile]).fetchall()
    def czeste(self, ile=8):
        widziane, w = set(), []
        for u, t, n in self.b.execute('select url, tytul, ile from historia where ost > ? order by ile desc, ost desc limit 200', (time.time() - 60 * 86400,)):
            h = host(u)
            if h and h not in widziane and n > 1 and not re.search(r'[?&]q=', u): widziane.add(h); w.append((u, t or h))
            if len(w) >= ile: break
        return w
    def usun(self, url): self.b.execute('delete from historia where url=?', (url,)); self.b.commit()
    def wyczysc(self, od=0): self.b.execute('delete from historia where ost >= ?', (od,)); self.b.commit()
    def zakladki(self): return self.b.execute('select url, tytul from zakladki order by kolej').fetchall()
    def jest(self, url): return self.b.execute('select 1 from zakladki where url=?', (url,)).fetchone() is not None
    def dodaj(self, url, tytul): self.b.execute('insert into zakladki values(?,?,?) on conflict(url) do update set tytul=excluded.tytul', (url, tytul or host(url), time.time())); self.b.commit()
    def usun_zakladke(self, url): self.b.execute('delete from zakladki where url=?', (url,)); self.b.commit()
    def podpowiedzi(self, q, ile=7):
        """Zakladki przed historia, czesciej odwiedzane wyzej."""
        s = [f'%{k}%' for k in q.split()]
        if not s: return []
        w = ' and '.join(['(url like ? or tytul like ?)'] * len(s)); a = [x for k in s for x in (k, k)]; r = [(u, t, True) for u, t in self.b.execute(f'select url, tytul from zakladki where {w} limit 3', a)]; mam = {x[0] for x in r}
        return (r + [(u, t, False) for u, t in self.b.execute(f'select url, tytul from historia where {w} order by (ile + (ost > {time.time() - 7 * 86400}) * 5) desc, length(url) limit ?', a + [ile]) if u not in mam])[:ile]
    def strona(self, h, klucz, wartosc=None, zapisz=False):
        """Ustawienia jednej strony: powiekszenie, reklamy, zgody."""
        r = self.b.execute('select dane from strony where host=?', (h,)).fetchone(); d = json.loads(r[0]) if r else {}
        if not zapisz: return d.get(klucz)
        d.pop(klucz, None) if wartosc is None else d.__setitem__(klucz, wartosc); self.b.execute('insert or replace into strony values(?,?)', (h, json.dumps(d))); self.b.commit()
    def importuj(self, html):
        """Zakladki z pliku HTML zapisanego przez Chrome, Firefox albo Edge."""
        import html as H
        n = 0
        for u, t in re.findall(r'<A\s[^>]*HREF="(https?://[^"]+)"[^>]*>(.*?)</A>', html, re.I | re.S): self.dodaj(H.unescape(u), H.unescape(re.sub(r'<[^>]+>', '', t)).strip()); n += 1
        return n

# ---------------------------------------------------------------- blokowanie reklam
# lista wbudowana: dziala od pierwszego uruchomienia; pelne listy (EasyList i polska) dociagaja sie potem w tle
SERWERY = '''doubleclick.net googlesyndication.com googleadservices.com google-analytics.com googletagmanager.com googletagservices.com adservice.google.com adnxs.com adsrvr.org adform.net criteo.com criteo.net taboola.com outbrain.com rubiconproject.com pubmatic.com openx.net
casalemedia.com smartadserver.com amazon-adsystem.com moatads.com scorecardresearch.com quantserve.com hotjar.com mouseflow.com fullstory.com clarity.ms bluekai.com demdex.net everesttech.net adsafeprotected.com doubleverify.com 2mdn.net advertising.com yieldmo.com sharethrough.com
teads.tv triplelift.com 3lift.com indexww.com lijit.com sovrn.com bidswitch.net mathtag.com rlcdn.com agkn.com tapad.com turn.com serving-sys.com flashtalking.com contextweb.com gumgum.com media.net popads.net popcash.net propellerads.com adcash.com exoclick.com exosrv.com juicyads.com trafficjunky.net
revcontent.com mgid.com zergnet.com onetag.com id5-sync.com adroll.com perfectaudience.com adkernel.com admixer.net adman.gr adocean.pl gemius.pl hit.gemius.pl adtraffic.pl adkontekst.pl netsprint.eu behavioralengine.com emediate.eu smaato.net inmobi.com unityads.unity3d.com applovin.com vungle.com
chartbeat.com chartbeat.net mxpnl.com mixpanel.com segment.io segment.com amplitude.com newrelic.com nr-data.net optimizely.com branch.io appsflyer.com adjust.com kochava.com connect.facebook.net pixel.facebook.com an.facebook.com analytics.twitter.com ads-twitter.com static.ads-twitter.com analytics.tiktok.com ads.linkedin.com px.ads.linkedin.com snap.licdn.com ads.pinterest.com bat.bing.com ads.yahoo.com analytics.yahoo.com mc.yandex.ru an.yandex.ru push.world pushnami.com onesignal.com izooto.com'''.split()
UKRYJ = '.adsbygoogle, ins.adsbygoogle, [id^="google_ads_iframe"], [id^="div-gpt-ad"], [data-ad-slot], [data-ad-client], .OUTBRAIN, .taboola-placeholder, [id^="taboola-"], .trc_rbox_container'
LISTY = ('https://easylist.to/easylist/easylist.txt', 'https://easylist.to/easylist/easyprivacy.txt', 'https://raw.githubusercontent.com/MajkiIT/polish-ads-filter/master/polish-adblock-filters/adblock.txt')
_TYPY = {'script': 'script', 'image': 'image', 'stylesheet': 'style-sheet', 'font': 'font', 'media': 'media', 'xmlhttprequest': 'fetch', 'websocket': 'websocket', 'subdocument': 'document', 'ping': 'ping', 'popup': 'popup'}

def _wzor(d): return r'^[^:]+:(//)?([^/]+\.)?' + d.replace('.', r'\.').replace('*', '.*')
def wbudowane(): return [{'trigger': {'url-filter': _wzor(d) + '[/:?]', 'load-type': ['third-party']}, 'action': {'type': 'block'}} for d in SERWERY] + [{'trigger': {'url-filter': '.*'}, 'action': {'type': 'css-display-none', 'selector': UKRYJ}}]
def przetlumacz(tekst, limit=60000):
    """Lista w formacie Adblock -> reguly WebKit. Bierze tylko to, co da sie zapisac bezpiecznie: jedna zla regula odrzucilaby cala liste."""
    blok, wyj, klasy = [], [], []
    for l in tekst.splitlines():
        l = l.strip()
        if not l or l[0] in '![' or '#@#' in l or '#?#' in l or '#$#' in l: continue
        if l.startswith('##'):
            if re.fullmatch(r'##[.#][A-Za-z][\w-]{3,60}', l): klasy.append(l[2:])
            continue
        if '##' in l: continue
        wolno = l.startswith('@@'); l = l[2:] if wolno else l; r, _d, o = l.partition('$'); o = [x for x in o.split(',') if x]
        m = re.fullmatch(r'\|\|([a-z0-9.-]+\.[a-z]{2,})(\^?|/[a-z0-9._/*=-]{0,80}\^?)(\*)?', r)
        if not m or m[2].count('*') > 1: continue
        t = {'url-filter': _wzor(m[1]) + ('[/:?&=]' if m[2] in ('^', '') else m[2].rstrip('^').replace('.', r'\.').replace('*', '.*'))}; typy = []; zle = False
        for x in o:
            if x == 'third-party': t['load-type'] = ['third-party']
            elif x == '~third-party': t['load-type'] = ['first-party']
            elif x in _TYPY: typy.append(_TYPY[x])
            elif x.startswith('domain='):
                d = x[7:].split('|')
                if any(not re.fullmatch(r'~?[a-z0-9.-]+\.[a-z]{2,}', y) for y in d) or len({y[0] == '~' for y in d}) > 1: zle = True; break
                t['unless-domain' if d[0][0] == '~' else 'if-domain'] = ['*' + y.lstrip('~') for y in d]
            else: zle = True; break
        if zle: continue
        if typy: t['resource-type'] = typy
        (wyj if wolno else blok).append({'trigger': t, 'action': {'type': 'ignore-previous-rules' if wolno else 'block'}})
    css = [{'trigger': {'url-filter': '.*'}, 'action': {'type': 'css-display-none', 'selector': ', '.join(klasy[i:i + 200])}} for i in range(0, min(len(klasy), 12000), 200)]
    return (blok[:limit] + css + wyj[:limit // 6])
