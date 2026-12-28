#!/usr/bin/python3
"""Silnik instalatora MistOS: przygotowuje dysk, kopiuje system i ustawia go. Dziala jako root, bez okien.
Dostaje na wejsciu JSON z wyborem uzytkownika, wypisuje wiersze JSON z postepem. Kasuje tylko dysk, ktory zgadza sie z opisem z okna (sciezka, rozmiar, numer seryjny)."""
import json, os, re, shutil, subprocess, sys, time, traceback

OBRAZ = os.environ.get('MISTOS_OBRAZ', '/cdrom/casper/filesystem.squashfs'); CEL = '/run/mistos-cel'; LOG = '/tmp/mistos-instalator.log'; GiB = 1 << 30; MIN = 20 * GiB
GRUPY = 'adm,cdrom,sudo,dip,plugdev,audio,video,input'
class Blad(Exception): pass
log = open(LOG, 'a', encoding='utf-8', buffering=1)
def mow(**d): print(json.dumps(d, ensure_ascii=False), flush=True)
def r(*p, wejscie=None, dobre=(0,), cicho=False, **k):
    """Uruchamia program i zapisuje go w dzienniku; hasla ida tylko przez wejscie, wiec ich tam nie ma."""
    log.write('$ ' + ' '.join(p) + '\n'); w = subprocess.run(p, input=wejscie, text=True, capture_output=True, env={**os.environ, 'LC_ALL': 'C.UTF-8', 'DEBIAN_FRONTEND': 'noninteractive'}, **k); o = (w.stdout + w.stderr).strip()
    if o and not cicho: log.write(o[-6000:] + '\n')
    if w.returncode not in dobre: l = [x.strip() for x in o.splitlines() if x.strip() and 'dmesg(1)' not in x]; raise Blad(l[-1] if l else f'{os.path.basename(p[0])}: {w.returncode}')
    return w.stdout
def ch(*p, **k): return r('chroot', CEL, *p, **k)
def pisz(p, t, tryb=0o644):
    p = CEL + p; os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f: f.write(t)
    os.chmod(p, tryb)
def bloki(*a): return json.loads(r('lsblk', '-J', '-b', '-o', 'NAME,PATH,SIZE,MODEL,SERIAL,TYPE,FSTYPE,PARTTYPE,MOUNTPOINTS,PKNAME', *a, cicho=True))['blockdevices']
def wszystkie(b): return [b] + [y for x in b.get('children', []) for y in wszystkie(x)]
def uuid(p): return r('blkid', '-s', 'UUID', '-o', 'value', p).strip()

# ---------------------------------------------------------------- sprawdzenie i dysk
def sprawdz(u):
    """Ostatnie sprawdzenie tuz przed kasowaniem."""
    if not re.fullmatch(r'/dev/[A-Za-z0-9/_-]+', u['dysk']): raise Blad('zla sciezka dysku')
    d = bloki(u['dysk'])[0]
    if d['type'] not in ('disk', 'loop'): raise Blad('to nie jest dysk')
    if int(d['size']) != int(u['rozmiar']) or (d.get('serial') or '') != (u.get('seryjny') or ''): raise Blad('dysk zmienil sie od czasu wyboru')
    zr = subprocess.run(['findmnt', '-nro', 'SOURCE', '/cdrom'], capture_output=True, text=True).stdout.strip()
    if zr and any(x['path'] == zr for x in wszystkie(d)): raise Blad('z tego nosnika dziala instalator')
    if u['tryb'] == 'caly' and int(d['size']) < MIN: raise Blad('dysk jest za maly')
    if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,30}', u['login']) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,62}', u['komputer']) or not re.fullmatch(r'[a-z]{2,3}_[A-Z]{2}', u['jezyk']) or not re.fullmatch(r'[A-Za-z0-9_+/-]+', u['strefa']) or not re.fullmatch(r'[a-z0-9_-]+', u['klawiatura']) or not re.fullmatch(r'[A-Za-z0-9_,-]*', u.get('wariant', '')): raise Blad('zle dane')
    if '\n' in u['haslo'] or not u['haslo'] or any(c in u['nazwa'] for c in ':\n,=') or '\n' in (u.get('szyfr') or ''): raise Blad('zle dane konta')
    if not os.path.exists(f"/usr/share/zoneinfo/{u['strefa']}"): raise Blad('nieznana strefa czasowa')
    if not os.path.exists(OBRAZ): raise Blad('brak obrazu systemu na nosniku')
    return d
def zwolnij(d):
    """Odmontowuje partycje dysku i wylacza jego swap."""
    for x in reversed(wszystkie(d)):
        for m in x.get('mountpoints') or []:
            if m == '[SWAP]': r('swapoff', x['path'])
            elif m: r('umount', '-R', m)
        if x['type'] == 'crypt': r('cryptsetup', 'close', x['name'], dobre=(0, 1, 4, 5))
        if x['type'] == 'lvm': r('dmsetup', 'remove', '--retry', x['name'], dobre=(0, 1))
def partycja(dysk, n): return f'{dysk}p{n}' if dysk[-1].isdigit() else f'{dysk}{n}'
def czekaj(p):
    for _i in range(50):
        if os.path.exists(p): return p
        time.sleep(.2)
    raise Blad(f'nie pojawila sie partycja {p}')
def nowe(dysk, przed):
    """Partycje, ktorych przedtem nie bylo, wedlug kolejnosci na dysku."""
    for _i in range(50):
        r('udevadm', 'settle', dobre=(0, 1), cicho=True); w = [x['path'] for x in bloki(dysk)[0].get('children', []) if x['path'] not in przed]
        if w and all(os.path.exists(x) for x in w): return w
        time.sleep(.2)
    raise Blad('nie pojawily sie nowe partycje')
def wolne(dysk):
    """Najwiekszy wolny obszar na dysku: (poczatek, koniec) w bajtach."""
    o = r('parted', '-ms', dysk, 'unit', 'B', 'print', 'free'); w = [(int(a), int(b)) for a, b in re.findall(r'^\d+:(\d+)B:(\d+)B:\d+B:free;', o, re.M)]; return max(w, key=lambda x: x[1] - x[0], default=(0, 0))
def podziel(u, efi):
    """Zwraca partycje: efi (albo None), boot (tylko przy szyfrowaniu) i glowna."""
    d = u['dysk']; sz = bool(u.get('szyfr')); P = lambda *a: r('parted', '-s', '-a', 'optimal', d, '--', *a)
    if u['tryb'] == 'wolne':   # obok innego systemu: tylko wolne miejsce, istniejace partycje zostaja nietkniete
        if not efi: raise Blad('instalacja obok innego systemu dziala tylko w trybie UEFI')
        e = next((x['path'] for x in bloki(d)[0].get('children', []) if (x.get('parttype') or '').lower() == 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b' and x.get('fstype') == 'vfat'), None); a, b = wolne(d)
        if not e: raise Blad('na dysku nie ma partycji EFI')
        if b - a < MIN: raise Blad('za malo wolnego miejsca')
        przed = [x['path'] for x in bloki(d)[0].get('children', [])]; M = 1 << 20; a = (a + M) // M * M; b = b // M * M - 1; bo = None
        if sz: P('mkpart', 'mistos-boot', 'ext4', f'{a}B', f'{a + GiB - 1}B'); bo = nowe(d, przed)[0]; przed.append(bo); a += GiB
        P('mkpart', 'mistos', 'ext4', f'{a}B', f'{b}B'); return e, bo, nowe(d, przed)[0], False
    r('wipefs', '-af', d); gpt = efi or bloki(d)[0]['size'] and int(bloki(d)[0]['size']) > 2 * 1024 * GiB; n = 1; e = bo = None; od = 1
    P('mklabel', 'gpt' if gpt else 'msdos')
    if efi: P('mkpart', 'EFI', 'fat32', '1MiB', '513MiB'); P('set', '1', 'esp', 'on'); e = 1; n, od = 2, 513
    elif gpt: P('mkpart', 'bios', '1MiB', '3MiB'); P('set', '1', 'bios_grub', 'on'); n, od = 2, 3
    nz = lambda t: t if gpt else 'primary'
    if sz: P('mkpart', nz('mistos-boot'), 'ext4', f'{od}MiB', f'{od + 1024}MiB'); bo = n; n, od = n + 1, od + 1024
    P('mkpart', nz('mistos'), 'ext4', f'{od}MiB', '100%'); gl = n
    if not gpt: P('set', str(bo or gl), 'boot', 'on')
    r('partprobe', d, dobre=(0, 1)); r('udevadm', 'settle', dobre=(0, 1)); w = [czekaj(partycja(d, x)) if x else None for x in (e, bo, gl)]
    if e: r('mkfs.fat', '-F', '32', '-n', 'EFI', w[0])
    return w[0], w[1], w[2], True

# ---------------------------------------------------------------- kopiowanie i ustawienia
def kopiuj():
    log.write(f'$ unsquashfs {OBRAZ}\n'); p = subprocess.Popen(['unsquashfs', '-f', '-n', '-percentage', '-d', CEL, OBRAZ], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); b = b''; ost = -1; kon = b''
    while True:
        c = os.read(p.stdout.fileno(), 4096)
        if not c: break
        b += c; kon = (kon + c)[-3000:]; m = re.findall(rb'(\d{1,3})\s', b)
        if m: b = b[b.rfind(m[-1]) + len(m[-1]):]; w = min(100, int(m[-1])); w != ost and mow(p=6 + w * 72 // 100, k='kopia'); ost = w
    if p.wait() not in (0, 2) or not os.path.exists(CEL + '/usr/bin/apt-get'): log.write(kon.decode(errors='replace')); raise Blad('kopiowanie systemu sie nie udalo: ' + kon.decode(errors='replace').strip().splitlines()[-1][:200])
def ustaw(u, e, bo, gl, mapa):
    w = [f'UUID={uuid(mapa or gl)} / ext4 defaults,noatime 0 1']
    if bo: w.append(f'UUID={uuid(bo)} /boot ext4 defaults 0 2')
    if e: w.append(f'UUID={uuid(e)} /boot/efi vfat umask=0077 0 1')
    pisz('/etc/fstab', '# partycje systemu (instalator MistOS)\n' + '\n'.join(w) + '\n')
    if mapa: pisz('/etc/crypttab', f'{os.path.basename(mapa)} UUID={uuid(gl)} none luks,discard\n', 0o600)
    j = u['jezyk'] + '.UTF-8'; pisz('/etc/default/locale', f'LANG={j}\n'); pisz('/etc/default/keyboard', f'XKBMODEL="pc105"\nXKBLAYOUT="{u["klawiatura"]}"\nXKBVARIANT="{u.get("wariant", "")}"\nXKBOPTIONS=""\nBACKSPACE="guess"\n')
    t = CEL + '/etc/localtime'; os.path.lexists(t) and os.remove(t); os.symlink(f"/usr/share/zoneinfo/{u['strefa']}", t); pisz('/etc/timezone', u['strefa'] + '\n')
    pisz('/etc/hostname', u['komputer'] + '\n'); pisz('/etc/hosts', f'127.0.0.1 localhost\n127.0.1.1 {u["komputer"]}\n\n::1 ip6-localhost ip6-loopback\nfe00::0 ip6-localnet\nff02::1 ip6-allnodes\nff02::2 ip6-allrouters\n')
    pisz('/etc/machine-id', ''); r('systemd-machine-id-setup', '--root', CEL)
    # zapisane sieci Wi-Fi przechodza na zainstalowany system
    zr = '/etc/NetworkManager/system-connections'
    for n in os.listdir(zr) if os.path.isdir(zr) else []:
        c = CEL + zr + '/' + n; shutil.copyfile(zr + '/' + n, c); os.chmod(c, 0o600)
def konto(u):
    ma = {l.split(':')[0] for l in open(CEL + '/etc/group', encoding='utf-8')}; ch('useradd', '-m', '-s', '/bin/bash', '-c', u['nazwa'], '-G', ','.join(g for g in GRUPY.split(',') if g in ma), u['login'])
    ch('chpasswd', wejscie=f"{u['login']}:{u['haslo']}\n"); p = CEL + '/etc/gdm3/custom.conf'; t = open(p, encoding='utf-8').read() if os.path.exists(p) else '[daemon]\n'
    if u.get('auto'):
        t = re.sub(r'^#?\s*AutomaticLogin(Enable)?\s*=.*\n', '', t, flags=re.M); t = t.replace('[daemon]\n', f"[daemon]\nAutomaticLoginEnable=true\nAutomaticLogin={u['login']}\n", 1); pisz('/etc/gdm3/custom.conf', t)
def porzadki():
    """Instalator i to, co dotyczy tylko nosnika, znika z zainstalowanego systemu."""
    ch('apt-get', '-y', 'purge', 'casper', 'calamares', dobre=(0, 100))
    for p in ('/usr/lib/mistos/rozgrzewka', '/usr/share/mistos-live', '/etc/calamares', '/usr/lib/systemd/system/mistos-live.service', '/usr/lib/systemd/system/mistos-rozgrzewka.service', '/etc/systemd/system/graphical.target.wants/mistos-live.service', '/etc/systemd/system/graphical.target.wants/mistos-rozgrzewka.service', '/usr/lib/systemd/system/graphical.target.wants/mistos-live.service', '/usr/lib/systemd/system/graphical.target.wants/mistos-rozgrzewka.service', '/usr/share/applications/mistos-instalator.desktop', '/usr/share/applications/io.calamares.calamares.desktop', '/usr/bin/mistos-instalator', '/usr/bin/mistos-calamares', '/usr/share/initramfs-tools/scripts/init-top/mistos-jezyk', '/etc/casper.conf', '/usr/local/sbin/locale-gen'):
        p = CEL + p; shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.path.lexists(p) and os.remove(p)
def rozruch(u, efi, inne, glowna):
    p = CEL + '/etc/default/grub'; t = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
    wyg = '/cdrom/boot/grub/mistos'; ladne = inne and os.path.exists(wyg + '/theme.txt')   # menu wyboru systemu wyglada tak samo jak menu na nosniku
    if ladne: shutil.copytree(wyg, CEL + '/boot/grub/mistos', dirs_exist_ok=True)
    for k, v in {'GRUB_DISTRIBUTOR': '"MistOS"', 'GRUB_CMDLINE_LINUX_DEFAULT': '"quiet splash"', 'GRUB_TIMEOUT': '6' if inne else '2', 'GRUB_TIMEOUT_STYLE': 'menu' if inne else 'hidden', **({'GRUB_DISABLE_OS_PROBER': 'false'} if inne else {}), **({'GRUB_THEME': '/boot/grub/mistos/theme.txt', 'GRUB_GFXMODE': 'auto'} if ladne else {})}.items():
        t = re.sub(rf'^#?\s*{k}=.*\n', '', t, flags=re.M) + f'{k}={v}\n'
    pisz('/etc/default/grub', t); ch('/usr/lib/mistos/ekran-jezyk', dobre=(0, 1, 127)); ch('update-initramfs', '-u', '-k', 'all'); mow(p=94, k='rozruch')
    if efi:
        nv = [] if os.path.isdir('/sys/firmware/efi/efivars') and os.listdir('/sys/firmware/efi/efivars') else ['--no-nvram']; z, c = CEL + '/boot/efi/EFI/ubuntu', CEL + '/boot/efi/EFI/BOOT'
        cudzy = inne and os.path.exists(c + '/BOOTX64.EFI')   # zapasowy plik startowy Windowsa zostaje taki, jaki byl, teraz i przy aktualizacjach
        if cudzy: nv.append('--no-extra-removable'); ch('debconf-set-selections', wejscie='grub-efi-amd64 grub2/no_efi_extra_removable boolean true\n', dobre=(0, 1))
        try: ch('grub-install', '--target=x86_64-efi', '--efi-directory=/boot/efi', '--bootloader-id=ubuntu', '--recheck', *nv)
        except Blad: ch('grub-install', '--target=x86_64-efi', '--efi-directory=/boot/efi', '--bootloader-id=ubuntu', '--recheck', *{*nv, '--no-nvram'})   # niektore plyty nie pozwalaja dopisac wpisu
        if not cudzy:   # zapasowa sciezka: plyty, ktore gubia wpisy, i dysk przelozony do innego komputera
            os.makedirs(c, exist_ok=True); shim = os.path.exists(z + '/shimx64.efi'); shutil.copyfile(z + ('/shimx64.efi' if shim else '/grubx64.efi'), c + '/BOOTX64.EFI')
            for n in ('grubx64.efi', 'mmx64.efi'): shim and os.path.exists(f'{z}/{n}') and shutil.copyfile(f'{z}/{n}', f'{c}/{n}')
    else: ch('grub-install', '--target=i386-pc', '--recheck', u['dysk'])
    ch('update-grub'); ch('/usr/lib/mistos/menu-startowe', dobre=(0, 1, 127))   # druga komenda skraca i tlumaczy nazwy w menu
    # nazwa typu /dev/sda2 moze sie zmienic po wyjeciu pendrive'a: rozruch zawsze po UUID (grub pomija go, gdy udev nie zdazyl)
    p = CEL + '/boot/grub/grub.cfg'; t = open(p, encoding='utf-8').read(); n = re.sub(r'(?<=\sroot=)' + re.escape(glowna) + r'(?=\s)', 'UUID=' + uuid(glowna), t) if not glowna.startswith('/dev/mapper/') else t
    if n != t: open(p, 'w', encoding='utf-8').write(n)
    if not re.search(r'^\s*linux\s.*\sroot=(UUID=|/dev/mapper/)', n, re.M): raise Blad('nie udalo sie ustawic rozruchu')

MONT = [('proc', 'proc', '/proc', []), ('sysfs', 'sysfs', '/sys', []), ('/dev', None, '/dev', ['--bind']), ('devpts', 'devpts', '/dev/pts', []), ('tmpfs', 'tmpfs', '/run', [])]
def odmontuj():
    subprocess.run(['umount', '-R', '-l', CEL], capture_output=True); subprocess.run(['cryptsetup', 'close', 'mistos-dysk'], capture_output=True)
def instaluj(u):
    d = sprawdz(u); efi = u.get('efi', os.path.isdir('/sys/firmware/efi')); inne = u['tryb'] == 'wolne'; mow(p=1, k='dysk'); odmontuj()
    if not inne: zwolnij(d)
    e, bo, gl, _nowy = podziel(u, efi); mow(p=3, k='dysk'); mapa = None
    if u.get('szyfr'): r('cryptsetup', 'luksFormat', '--batch-mode', '--type', 'luks2', '--key-file', '-', gl, wejscie=u['szyfr']); r('cryptsetup', 'open', '--key-file', '-', gl, 'mistos-dysk', wejscie=u['szyfr']); mapa = '/dev/mapper/mistos-dysk'; r('mkfs.ext4', '-qF', '-L', 'mistos-boot', bo)
    r('mkfs.ext4', '-qF', '-L', 'mistos', mapa or gl); r('udevadm', 'settle', dobre=(0, 1), cicho=True); os.makedirs(CEL, exist_ok=True); r('mount', mapa or gl, CEL)
    for p, m in ((bo, '/boot'), (e, '/boot/efi')):
        if p: os.makedirs(CEL + m, exist_ok=True); r('mount', p, CEL + m)
    mow(p=6, k='kopia'); kopiuj(); mow(p=79, k='ustawienia')
    for z, t, m, o in MONT: os.makedirs(CEL + m, exist_ok=True); r('mount', *(['-t', t] if t else []), *o, z, CEL + m)
    if efi and os.path.isdir('/sys/firmware/efi/efivars'): r('mount', '-t', 'efivarfs', 'efivarfs', CEL + '/sys/firmware/efi/efivars', dobre=(0, 1, 32))
    if os.path.isdir('/run/udev'): os.makedirs(CEL + '/run/udev', exist_ok=True); r('mount', '--bind', '/run/udev', CEL + '/run/udev')
    ustaw(u, e, bo, gl, mapa); konto(u); mow(p=82, k='porzadki'); porzadki(); mow(p=86, k='rozruch'); rozruch(u, efi, inne, mapa or gl); mow(p=98, k='koniec'); shutil.copyfile(LOG, CEL + '/var/log/mistos-instalator.log'); os.chmod(CEL + '/var/log/mistos-instalator.log', 0o600); r('sync')
def main():
    if os.geteuid(): sys.exit('potrzebny root')
    u = json.loads(sys.stdin.readline()); log.write(f"=== {time.ctime()} dysk {u.get('dysk')} tryb {u.get('tryb')} szyfr {bool(u.get('szyfr'))}\n")
    try: instaluj(u); odmontuj(); mow(p=100, k='gotowe', ok=True)
    except BaseException as e: log.write(traceback.format_exc()); odmontuj(); mow(blad=str(e)[:400] or type(e).__name__); sys.exit(1)   # kazdy blad: posprzatac i powiedziec, co sie stalo
if __name__ == '__main__': main()
