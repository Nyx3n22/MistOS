"""Poprzednie wersje plikow. Programy MistOS odkladaja kopie tuz przed zapisem, a we Wlasciwosciach mozna ja zrobic recznie i przywrocic."""
import hashlib, os, re, shutil, subprocess, time
from gi.repository import GLib

KAT = os.path.join(GLib.get_user_data_dir(), 'mistos', 'wersje'); ILE, DNI, MAX = 20, 90, 200_000_000
def _kat(p): return os.path.join(KAT, hashlib.sha1(os.path.realpath(p).encode('utf-8', 'surrogateescape')).hexdigest()[:20])
def _suma(p):
    with open(p, 'rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()[:10]
def _wlasne(p):
    k = _kat(p); w = []
    for n in os.listdir(k) if os.path.isdir(k) else []:
        m = re.fullmatch(r'(\d+)-([0-9a-f]{10})', n)
        if m: w.append((int(m[1]) / 1000, os.path.join(k, n), 'mistos'))
    return sorted(w, reverse=True)
def zachowaj(p):
    """Odklada kopie obecnej tresci. Zwraca False, gdy nic sie nie zmienilo albo plik jest za duzy."""
    try:
        if not os.path.isfile(p) or not 0 < os.path.getsize(p) <= MAX: return False
        s, w, k = _suma(p), _wlasne(p), _kat(p)
        if w and w[0][1].endswith(s): return False
        os.makedirs(k, mode=0o700, exist_ok=True); c = os.path.join(k, f'{int(time.time() * 1000)}-{s}')
        subprocess.run(['cp', '--reflink=auto', '--', p, c], check=True, capture_output=True); os.chmod(c, 0o600)
        with open(os.path.join(k, 'sciezka'), 'w', encoding='utf-8', errors='surrogateescape') as f: f.write(os.path.realpath(p))
        for i, (t, x, _s) in enumerate([(time.time(), c, '')] + w):
            if i >= ILE or i >= 3 and time.time() - t > DNI * 86400: os.remove(x)
        return True
    except (OSError, subprocess.CalledProcessError): return False
def lista(p):
    """[(czas, plik, skad)] od najnowszej: kopie MistOS i 30 dni wersji ze Skyfold."""
    w = _wlasne(p)
    try:
        import skyfold as S; r = os.path.realpath(p); f = os.path.realpath(S.FOLDER)
        if r.startswith(f + os.sep):
            b, e = os.path.splitext(os.path.relpath(r, f))
            for d in os.listdir(S.WERSJE) if os.path.isdir(S.WERSJE) else []:
                kd = os.path.join(S.WERSJE, d, os.path.dirname(b)); nb = os.path.basename(b)
                for n in os.listdir(kd) if os.path.isdir(kd) else []:
                    if re.fullmatch(re.escape(nb) + r'( \(\d+\))?' + re.escape(e), n): x = os.path.join(kd, n); w.append((os.path.getmtime(x), x, 'skyfold'))
    except (ImportError, OSError): pass
    return sorted(w, reverse=True)
def przywroc(p, x):
    """Obecna tresc tez zostaje jako wersja, wiec przywrocenie da sie cofnac."""
    zachowaj(p); t = p + '.przywracane'; shutil.copyfile(x, t)
    if os.path.exists(p): shutil.copymode(p, t)
    os.replace(t, p)
def usun(x): os.remove(x)
def przenies(p, n):
    """Po zmianie nazwy pliku jego wersje ida za nim."""
    a, b = _kat(p), _kat(n)
    if os.path.isdir(a) and not os.path.exists(b): os.rename(a, b)
