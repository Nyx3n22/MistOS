"""Spis urzadzen komputera z /sys, lspci i lsblk. Bez okien, dziala bez hasla i bez internetu."""
import json, os, re, subprocess
from tlumaczenia import _

DZIALY = (  # klucz, nazwa, ikona, kolor
    ('grafika', 'Karty graficzne', 'video-display-symbolic', 'fiolet'), ('ekrany', 'Ekrany', 'preferences-desktop-display-symbolic', 'niebieski'), ('procesor', 'Procesor i pamięć', 'power-profile-performance-symbolic', 'czerwony'), ('dyski', 'Dyski', 'drive-harddisk-symbolic', 'pomarancz'), ('siec', 'Sieć i Bluetooth', 'network-wireless-symbolic', 'morski'), ('dzwiek', 'Dźwięk', 'audio-speakers-symbolic', 'zielony'),
    ('wejscie', 'Klawiatury, myszy i pady', 'input-keyboard-symbolic', 'roz'), ('kamery', 'Kamery', 'camera-web-symbolic', 'zolty'), ('usb', 'Urządzenia USB', 'media-removable-symbolic', 'niebieski'), ('bateria', 'Baterie', 'battery-symbolic', 'zielony'), ('system', 'Płyta główna', 'computer-symbolic', 'szary'))
def czytaj(p, d=''):
    try:
        with open(p, encoding='utf-8', errors='replace') as f: return f.read().strip()
    except OSError: return d
def wynik(*p):
    try: return subprocess.run(p, capture_output=True, text=True, errors='replace', timeout=10, env={**os.environ, 'LC_ALL': 'C.UTF-8'}).stdout
    except (OSError, subprocess.TimeoutExpired): return ''
def ladnie(t): return re.sub(r'\s+', ' ', re.sub(r'\b(Corporation|Co\., Ltd\.?|Inc\.?|Ltd\.?|Technology|Semiconductor)\b,?', '', t)).strip(' ,')
class Urz:
    """Jedno urzadzenie: dzial, nazwa, krotki opis, szczegoly [(etykieta, wartosc)] i stan ('ok', 'brak' sterownika, 'wyl')."""
    def __init__(self, dzial, nazwa, opis='', szczeg=(), stan='ok', sterownik='', klucz=''): self.dzial, self.nazwa, self.opis, self.stan, self.sterownik = dzial, nazwa or _('Nieznane urządzenie'), opis, stan, sterownik; self.szczeg = [(a, str(b)) for a, b in szczeg if b]; self.klucz = klucz or nazwa

BEZ_STEROWNIKA_OK = ('bridge', 'memory', 'smbus', 'signal processing', 'encryption', 'system peripheral', 'communication controller', 'performance counters', 'non-essential', 'unassigned', 'pic', 'iommu', 'generic system', 'isa', 'host', 'serial')
def pci():
    for b in wynik('lspci', '-Dvmmknn').split('\n\n'):
        d = dict(l.split(':\t', 1) for l in b.splitlines() if ':\t' in l)
        if 'Class' not in d: continue
        k = d['Class'].casefold(); bez = lambda t: re.sub(r' \[[0-9a-f]{4}\]$', '', t); naz = bez(d.get('Device', '')); pro = ladnie(bez(d.get('Vendor', ''))); st = d.get('Driver', '')
        dz = 'grafika' if any(x in k for x in ('vga', '3d controller', 'display controller')) else 'dzwiek' if 'audio' in k else 'siec' if any(x in k for x in ('network', 'ethernet')) else 'dyski' if any(x in k for x in ('non-volatile', 'sata', 'raid', 'ide interface', 'scsi', 'mass storage')) else 'usb' if 'usb controller' in k else 'system'
        m = re.search(r'\[([^\]]+)\]$', naz); ladna = m[1] if m and dz == 'grafika' else naz
        yield Urz(dz, ladna, pro, ((_('Producent'), pro), (_('Pełna nazwa'), naz), (_('Rodzaj'), bez(d['Class'])), (_('Sterownik'), st or _('brak')), (_('Dostępne moduły'), d.get('Module', '')), (_('Identyfikator'), ':'.join(re.findall(r'\[([0-9a-f]{4})\]$', d.get('Vendor', '')) + re.findall(r'\[([0-9a-f]{4})\]$', d.get('Device', '')))), (_('Złącze'), 'PCI ' + d.get('Slot', ''))), 'ok' if st or any(x in k for x in BEZ_STEROWNIKA_OK) else 'brak', st, 'pci' + d.get('Slot', ''))
KLASY_USB = {'01': 'dzwiek', '0e': 'kamery', 'e0': 'siec', '03': 'wejscie', '08': 'dyski', '07': 'usb', '02': 'siec'}
PREDKOSC = {'1.5': 'USB 1', '12': 'USB 1.1', '480': 'USB 2.0', '5000': 'USB 3 (5 Gb/s)', '10000': 'USB 3 (10 Gb/s)', '20000': 'USB 3 (20 Gb/s)', '40000': 'USB4 (40 Gb/s)'}
def usb():
    K = '/sys/bus/usb/devices'
    for n in sorted(os.listdir(K)) if os.path.isdir(K) else []:
        if ':' in n or n.startswith('usb'): continue
        p = f'{K}/{n}'; r = lambda x: czytaj(f'{p}/{x}'); kl, st = [], []
        for i in os.listdir(p):
            if i.startswith(n + ':'): kl.append(czytaj(f'{p}/{i}/bInterfaceClass')); s = os.path.realpath(f'{p}/{i}/driver'); os.path.exists(f'{p}/{i}/driver') and st.append(os.path.basename(s))
        if r('bDeviceClass') == '09': dz, naz = 'usb', r('product') or _('Rozdzielacz USB')
        else: dz = next((KLASY_USB[k] for k in ('0e', 'e0', '08', '03', '01', '02', '07') if k in kl), 'usb'); naz = r('product')
        if not naz: m = re.search(rf'ID {r("idVendor")}:{r("idProduct")} (.+)', wynik('lsusb', '-d', f'{r("idVendor")}:{r("idProduct")}')); naz = m[1] if m else _('Urządzenie USB')
        yield Urz(dz, naz, ladnie(r('manufacturer')) or 'USB', ((_('Producent'), r('manufacturer')), (_('Sterownik'), ', '.join(sorted(set(st))) or _('brak')), (_('Szybkość'), PREDKOSC.get(r('speed'), r('speed') + ' Mb/s')), (_('Pobór prądu'), r('bMaxPower')), (_('Numer seryjny'), r('serial')), (_('Identyfikator'), f'{r("idVendor")}:{r("idProduct")}'), (_('Złącze'), 'USB ' + n)), 'ok' if st or r('bDeviceClass') == '09' else 'brak', ', '.join(sorted(set(st))), 'usb' + n)
def rozm(b): b = float(b); return next(f'{b / k:.0f} {j}' if b / k >= 10 else f'{b / k:.1f} {j}' for k, j in ((1e12, 'TB'), (1e9, 'GB'), (1e6, 'MB'), (1, 'B')) if b >= k or k == 1)
def dyski():
    try: l = json.loads(wynik('lsblk', '-J', '-b', '-d', '-o', 'NAME,MODEL,SIZE,ROTA,TRAN,SERIAL,TYPE,RM,VENDOR') or '{}').get('blockdevices', [])
    except ValueError: l = []
    for d in l:
        if d['type'] not in ('disk', 'rom') or d['name'].startswith(('zram', 'loop', 'ram')): continue
        rom = d['type'] == 'rom'; rodz = _('Napęd płyt') if rom else _('Pamięć przenośna') if d['rm'] else _('Dysk SSD') if not d['rota'] else _('Dysk talerzowy (HDD)')
        yield Urz('dyski', (d['model'] or '').strip() or d['name'], rodz + (f' · {rozm(d["size"])}' if d['size'] and not rom else ''), ((_('Rodzaj'), rodz), (_('Pojemność'), rozm(d['size']) if d['size'] else ''), (_('Złącze'), (d['tran'] or '').upper()), (_('Numer seryjny'), d['serial']), (_('Nazwa w systemie'), '/dev/' + d['name'])), klucz='dysk' + d['name'])
def wejscie():
    widziane = set()
    for b in czytaj('/proc/bus/input/devices').split('\n\n'):
        n = re.search(r'N: Name="(.*)"', b); h = re.search(r'H: Handlers=(.*)', b); s = re.search(r'S: Sysfs=(.*)', b)
        if not n or not h or n[1] in widziane or re.search(r'button|switch|speaker|video bus|hdmi|headphone|mic|hotkey|wmi', n[1], re.I): continue
        ha = h[1].split(); rodz = _('Pad') if any(x.startswith('js') for x in ha) else _('Płytka dotykowa') if re.search(r'touchpad|trackpad', n[1], re.I) else _('Mysz') if any(x.startswith('mouse') for x in ha) else _('Klawiatura') if 'kbd' in ha else None
        if not rodz: continue
        widziane.add(n[1]); szy = {'0003': 'USB', '0005': 'Bluetooth', '0011': 'PS/2', '0018': 'I²C'}.get((re.search(r'Bus=(\w+)', b) or ['', ''])[1], '')
        yield Urz('wejscie', n[1], rodz + (f' · {szy}' if szy else ''), ((_('Rodzaj'), rodz), (_('Złącze'), szy), (_('Miejsce'), s[1] if s else '')), klucz='we' + n[1])
def ekrany():
    K = '/sys/class/drm'
    for n in sorted(os.listdir(K)) if os.path.isdir(K) else []:
        if czytaj(f'{K}/{n}/status') != 'connected': continue
        naz = ''; e = b''
        try: e = open(f'{K}/{n}/edid', 'rb').read()
        except OSError: pass
        for i in range(54, 109, 18):
            if len(e) >= i + 18 and e[i:i + 4] == b'\0\0\0\xfc': naz = e[i + 5:i + 18].split(b'\n')[0].decode('latin-1').strip()
        zl = re.sub(r'^card\d+-', '', n); tr = czytaj(f'{K}/{n}/modes').splitlines(); cm = f'{e[21]} × {e[22]} cm' if len(e) > 22 and e[21] else ''; cal = f'{((e[21] ** 2 + e[22] ** 2) ** .5) / 2.54:.1f}"' if cm else ''
        yield Urz('ekrany', naz or (_('Ekran wbudowany') if zl.startswith(('eDP', 'LVDS')) else _('Ekran')), ' · '.join(x for x in (zl, tr[0].replace('x', ' × ') if tr else '', cal) if x), ((_('Złącze'), zl), (_('Najwyższa rozdzielczość'), tr[0].replace('x', ' × ') if tr else ''), (_('Wymiary'), cm), (_('Rok produkcji'), 1990 + e[17] if len(e) > 17 and e[17] else '')), klucz='ek' + n)
def reszta():
    c = czytaj('/proc/cpuinfo'); m = re.search(r'model name\s*:\s*(.+)', c); w = os.cpu_count() or 1; rdz = re.search(r'cpu cores\s*:\s*(\d+)', c); fr = czytaj('/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq'); wirt = wynik('systemd-detect-virt', '--vm').strip()
    yield Urz('procesor', m[1].strip() if m else _('Procesor'), _('Rdzenie: {}, wątki: {}').format(rdz[1] if rdz else w, w), ((_('Rdzenie'), rdz[1] if rdz else w), (_('Wątki'), w), (_('Najwyższa szybkość'), f'{int(fr) / 1e6:.2f} GHz' if fr.isdigit() else ''), (_('Pamięć podręczna'), (re.search(r'cache size\s*:\s*(.+)', c) or ['', ''])[1]), (_('Sterownik'), czytaj('/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver'))), klucz='cpu')
    ram = re.search(r'MemTotal:\s+(\d+)', czytaj('/proc/meminfo')); yield Urz('procesor', _('Pamięć RAM'), rozm(int(ram[1]) * 1024) if ram else '', ((_('Rozmiar'), rozm(int(ram[1]) * 1024) if ram else ''),), klucz='ram')
    D = '/sys/class/dmi/id'; plyta = ' '.join(x for x in (czytaj(D + '/board_vendor'), czytaj(D + '/board_name')) if x and 'default' not in x.casefold()); prod = ' '.join(x for x in (czytaj(D + '/sys_vendor'), czytaj(D + '/product_name')) if x and 'default' not in x.casefold())
    yield Urz('system', prod or _('Komputer'), _('Maszyna wirtualna') + f' ({wirt})' if wirt and wirt != 'none' else _('Komputer'), ((_('Model'), prod), (_('Płyta główna'), plyta), (_('Wersja BIOS'), czytaj(D + '/bios_version')), (_('Data BIOS'), czytaj(D + '/bios_date')), (_('Uruchamianie'), 'UEFI' if os.path.isdir('/sys/firmware/efi') else 'BIOS')), klucz='plyta')
    K = '/sys/class/power_supply'
    for n in sorted(os.listdir(K)) if os.path.isdir(K) else []:
        r = lambda x: czytaj(f'{K}/{n}/{x}')
        if r('type') != 'Battery': continue
        pel, nowa = (r('energy_full') or r('charge_full')), (r('energy_full_design') or r('charge_full_design')); zdr = f'{100 * int(pel) / int(nowa):.0f}%' if pel.isdigit() and nowa.isdigit() and int(nowa) else ''
        yield Urz('bateria', ' '.join(x for x in (r('manufacturer'), r('model_name')) if x) or _('Bateria'), f'{r("capacity")}%' + (f' · {_("kondycja")} {zdr}' if zdr else ''), ((_('Naładowanie'), r('capacity') + '%'), (_('Kondycja'), zdr), (_('Liczba ładowań'), r('cycle_count') if r('cycle_count') not in ('', '0') else ''), (_('Rodzaj'), r('technology')), (_('Stan'), {'Charging': _('ładuje się'), 'Discharging': _('praca na baterii'), 'Full': _('naładowana'), 'Not charging': _('podłączona')}.get(r('status'), r('status')))), klucz='bat' + n)
def spis():
    """Wszystkie urzadzenia; blad w jednym zrodle nie zabiera pozostalych."""
    w, byly = [], set()
    for f in (pci, usb, dyski, wejscie, ekrany, reszta):
        try:
            for u in f():
                if u.klucz not in byly: byly.add(u.klucz); w.append(u)
        except (OSError, ValueError, KeyError, IndexError) as e: print('urzadzenia:', f.__name__, repr(e))
    return w
def modul(nazwa):
    """Opis modulu jadra: [(etykieta, wartosc)]."""
    o = wynik('modinfo', nazwa.split(',')[0].strip()); g = lambda k: (re.search(rf'^{k}:\s+(.+)$', o, re.M) or ['', ''])[1]; return [(a, b) for a, b in ((_('Opis sterownika'), g('description')), (_('Wersja sterownika'), g('version')), (_('Licencja'), g('license'))) if b]
