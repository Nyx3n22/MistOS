"""Podpisy cyfrowe w plikach: programy Windows (Authenticode), PDF, JAR/APK, AppImage i osobne pliki .asc/.sig oraz aktualizacje MistOS.
Sprawdzamy, czy tresc zgadza sie z podpisem. Kto podpisal, czytamy z certyfikatu w pliku."""
import hashlib, os, re, struct, subprocess, zipfile
from tlumaczenia import _

ALGO = ('sha256', 'sha1', 'sha384', 'sha512')
def _certy(der):
    from cryptography.hazmat.primitives.serialization import pkcs7
    return pkcs7.load_der_pkcs7_certificates(der)
def _nazwa(n):
    from cryptography.x509.oid import NameOID as O
    for o in (O.COMMON_NAME, O.ORGANIZATION_NAME):
        w = n.get_attributes_for_oid(o)
        if w: return str(w[0].value)
    return n.rfc4514_string()
def _opis(der, calosc):
    """Podpisujacy to certyfikat, ktory nie wystawil zadnego innego z paczki; znacznik czasu ma wlasne certyfikaty."""
    from cryptography import x509; import datetime
    c = _certy(der)
    if not c: return None
    wyst = {x.issuer for x in c if x.issuer != x.subject}; kon = [x for x in c if x.subject not in wyst] or c
    def do_kodu(x):
        try: return x509.oid.ExtendedKeyUsageOID.TIME_STAMPING not in x.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
        except x509.ExtensionNotFound: return True
    x = next((k for k in kon if do_kodu(k)), kon[0]); m = re.search(rb'\x2a\x86\x48\x86\xf7\x0d\x01\x09\x05\x31.(?:\x17\x0d(\d{12})Z|\x18\x0f(\d{14})Z)', der, re.S); kiedy = None
    if m: kiedy = datetime.datetime.strptime((m[1] or m[2]).decode(), '%y%m%d%H%M%S' if m[1] else '%Y%m%d%H%M%S').replace(tzinfo=datetime.timezone.utc).timestamp()
    return {'kto': _nazwa(x.subject), 'wystawca': _nazwa(x.issuer), 'od': x.not_valid_before_utc.timestamp(), 'do': x.not_valid_after_utc.timestamp(), 'kiedy': kiedy, 'calosc': calosc, 'sam': x.issuer == x.subject}
def pe(p):
    """Programy i biblioteki Windows: skrot liczony jak w Authenticode, bez sumy kontrolnej i samego podpisu."""
    with open(p, 'rb') as f: d = f.read(4096); f.seek(0, 2); rozm = f.tell()
    if d[:2] != b'MZ' or len(d) < 64: return []
    o = struct.unpack_from('<I', d, 60)[0]
    if o + 200 > len(d) or d[o:o + 4] != b'PE\0\0': return []
    opt = o + 24; kat = opt + (112 if struct.unpack_from('<H', d, opt)[0] == 0x20b else 96) + 32; poz, dl = struct.unpack_from('<II', d, kat)
    if not poz or poz + dl > rozm: return []
    h = {a: hashlib.new(a) for a in ALGO}
    with open(p, 'rb') as f:
        for a, b in ((0, opt + 64), (opt + 68, kat), (kat + 8, poz), (poz + dl, rozm)):
            f.seek(a); zost = b - a
            while zost > 0:
                x = f.read(min(1 << 20, zost)); zost -= len(x)
                if not x: break
                for y in h.values(): y.update(x)
        f.seek(poz); blok = f.read(dl)
    w, i = [], 0
    while i + 8 < len(blok):
        n, _r, typ = struct.unpack_from('<IHH', blok, i)
        if n < 9: break
        der = blok[i + 8:i + n]; typ == 2 and w.append(_opis(der, any(y.digest() in der for y in h.values()))); i += (n + 7) & ~7
    return [x for x in w if x]
def pdf(p):
    if os.path.getsize(p) > 300_000_000: return []
    d = open(p, 'rb').read(); w = []
    for m in re.finditer(rb'/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]', d):
        a, b, c, e = map(int, m.groups()); h = re.search(rb'<([0-9A-Fa-f\s]+)>', d[a + b:c])
        if not h: continue
        der = bytes.fromhex(h[1].decode()); t = d[a:a + b] + d[c:c + e]; x = _opis(der, any(hashlib.new(g, t).digest() in der for g in ALGO))
        if x: x['uwaga'] = '' if c + e >= len(d.rstrip()) else _('Po podpisaniu coś do pliku dopisano.'); w.append(x)
    return w
def zipowy(p):
    try:
        with zipfile.ZipFile(p) as z: return [x for n in z.namelist() if re.fullmatch(r'META-INF/[^/]+\.(RSA|DSA|EC)', n, re.I) and (x := _opis(z.read(n), None))]
    except (zipfile.BadZipFile, OSError): return []
def msi(p):
    d = open(p, 'rb').read(400_000_000)
    for m in re.finditer(rb'\x30\x82(..)\x06\x09\x2a\x86\x48\x86\xf7\x0d\x01\x07\x02', d, re.S):
        try: x = _opis(d[m.start():m.start() + 4 + int.from_bytes(m[1], 'big')], None)
        except ValueError: continue
        if x: return [x]
    return []
def osobny(p):
    """plik.asc albo plik.sig obok: sprawdza GnuPG."""
    for s in ('.asc', '.sig', '.gpg'):
        if not os.path.isfile(p + s): continue
        r = subprocess.run(['gpg', '--batch', '--status-fd', '1', '--verify', p + s, p], capture_output=True, text=True, errors='replace').stdout; m = re.search(r'\[GNUPG:\] (GOODSIG|EXPKEYSIG|BADSIG|ERRSIG) (\S+) ?(.*)', r)
        if m: t = re.search(r'VALIDSIG \S+ \S+ (\d+)', r); return [{'kto': m[3] if m[1] != 'ERRSIG' else _('Nieznany klucz {}').format(m[2]), 'wystawca': 'OpenPGP · ' + m[2], 'od': None, 'do': None, 'kiedy': int(t[1]) if t else None, 'calosc': None if m[1] == 'ERRSIG' else m[1] != 'BADSIG', 'sam': False, 'uwaga': _('Nie masz klucza tej osoby, więc podpisu nie da się sprawdzić.') if m[1] == 'ERRSIG' else ''}]
    return []
def mistos(p):
    from cryptography.exceptions import InvalidSignature; from cryptography.hazmat.primitives.serialization import load_pem_public_key
    with open(p, 'rb') as f:
        if f.read(7) != b'MISTOS1': return []
        f.read(1); s, t = f.read(64), f.read()
    try: load_pem_public_key(open('/usr/share/mistos/aktualizacje.pem', 'rb').read()).verify(s, t); ok = True
    except InvalidSignature: ok = False
    return [{'kto': 'MistOS', 'wystawca': 'Ed25519', 'od': None, 'do': None, 'kiedy': None, 'calosc': ok, 'sam': False}]
RODZAJE = {'.exe': pe, '.dll': pe, '.sys': pe, '.ocx': pe, '.efi': pe, '.msi': msi, '.pdf': pdf, '.jar': zipowy, '.apk': zipowy, '.mistos': mistos}
def moze(p): return os.path.splitext(p)[1].lower() in RODZAJE or any(os.path.isfile(p + s) for s in ('.asc', '.sig', '.gpg'))
def czytaj(p):
    try: return (RODZAJE.get(os.path.splitext(p)[1].lower(), lambda _p: [])(p) or []) + osobny(p)
    except (OSError, ValueError, struct.error, ImportError): return []
