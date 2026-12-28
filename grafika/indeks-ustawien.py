#!/usr/bin/env python3
"""Tworzy indeks wszystkich opcji Ustawien (dla wyszukiwarki) z kodu stron. Uruchamia go pakiet.sh."""
import ast, os
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rootfs-overlay', 'usr', 'share', 'mistos')
OPCJE = {'lista', 'przelacznik', 'suwak', 'wiersz', 'tak_nie', 'prz', 'lis', 'suw', 'wybor', 'rozm', 'wiersz_kolor', 'grupa'}
def napis(n): return n.args[0].value if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == '_' and n.args and isinstance(n.args[0], ast.Constant) else n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None
def wywolania(w): return sorted((n for n in ast.walk(w) if isinstance(n, ast.Call)), key=lambda n: (n.lineno, n.col_offset))
def nazwa(n): return getattr(n.func, 'id', None) or getattr(n.func, 'attr', None)
wyn, znane = [], set()
def dodaj(s, z, zn, o):
    if o and len(o) > 2 and (s, z, o) not in znane: znane.add((s, z, o)); wyn.append((s, z, zn, o))
def tytul(n):
    for a in n.args[:2]:
        t = napis(a)
        if t: return t
    return next((napis(k.value) for k in n.keywords if k.arg == 'title'), None)
drz = ast.parse(open(os.path.join(B, 'personalizacja.py'), encoding='utf-8').read()); kl = next(k for k in drz.body if isinstance(k, ast.ClassDef) and k.name == 'Personalizacja'); met = {m.name: m for m in kl.body if isinstance(m, ast.FunctionDef)}
for e in [e for d in next(n for n in ast.walk(met['__init__']) if isinstance(n, ast.For)).iter.elts for e in d.elts[1].elts]:
    i, t, _o, _ik, _k, f = e.elts; dodaj('personalizacja', i.value, None, napis(t))
    for n in wywolania(met[f.attr]):
        if nazwa(n) in OPCJE or nazwa(n) == 'ActionRow': dodaj('personalizacja', i.value, napis(t), tytul(n))
drz = ast.parse(open(os.path.join(B, 'panele.py'), encoding='utf-8').read()); st = next(n.value for n in drz.body if isinstance(n, ast.Assign) and n.targets[0].id == 'STRONY'); str_ = {v.id: k.value for k, v in zip(st.keys, st.values)}
cen = ast.parse(open(os.path.join(B, 'centrum.py'), encoding='utf-8').read()); str_.update({'Aktualizacje': 'aktualizacje', 'Ochrona': 'ochrona', 'Przegladarki': 'przegladarki', 'Konto': 'konto', 'Skyfold': 'skyfold'}); kon = ast.parse(open(os.path.join(B, 'konto.py'), encoding='utf-8').read())
for kl in [k for d in (drz, cen, kon) for k in d.body if isinstance(k, ast.ClassDef) and k.name in str_]:
    s, z, zn = str_[kl.name], None, None; zak = {}
    for m in (m for m in kl.body if isinstance(m, ast.FunctionDef)):
        if m.name in zak: z, zn = zak[m.name]
        for n in wywolania(m):
            if nazwa(n) == 'zakladka' and n.args and isinstance(n.args[0], ast.Constant):
                z, zn = n.args[0].value, napis(n.args[1]); dodaj(s, z, None, zn)
                if len(n.args) > 3: zak[n.args[3].attr] = (z, zn); 
            elif nazwa(n) == 'podstrona': dodaj(s, n.args[0].value, None, napis(n.args[1])); zak[n.args[4].attr] = (n.args[0].value, napis(n.args[1]))
            elif nazwa(n) in OPCJE or nazwa(n) in ('ActionRow', 'EntryRow', 'SwitchRow', 'ExpanderRow'): dodaj(s, z, zn, tytul(n))
        if m.name in ('buduj', '__init__'): pierwsza = z
with open(os.path.join(B, 'indeks_ustawien.py'), 'w', encoding='utf-8') as f: f.write('"""Plik tworzony przez grafika/indeks-ustawien.py: (strona, zakladka, nazwa zakladki, opcja)."""\nINDEKS = (\n' + ''.join(f'    {w!r},\n' for w in wyn) + ')\n')
print('indeks ustawien:', len(wyn), 'opcji')
