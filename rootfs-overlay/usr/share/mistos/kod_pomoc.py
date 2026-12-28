"""Pomocnik MistCode w osobnym procesie: podpowiedzi z analizy Pythona i szukanie bledow. Dzieki temu pisanie nigdy na nie nie czeka.
Wejscie i wyjscie: po jednym obiekcie JSON w wierszu."""
import json, os, sys
TYP = {'function': 'f', 'class': 'k', 'module': 'm', 'keyword': 's', 'property': 'w', 'statement': 'v', 'instance': 'v', 'param': 'v', 'path': 'v'}
def podpowiedzi(p):
    try: import jedi
    except ImportError: return []
    jedi.settings.fast_parser = True
    try: return [(c.name, TYP.get(c.type, 'v')) for c in jedi.Script(p['t'], path=p.get('s') or None).complete(p['w'], p['k'])[:300] if c.type != 'keyword']
    except Exception: return []   # jedi potrafi zgubic sie w niedokonczonym kodzie; zostaja podpowiedzi podstawowe
def bledy(p):
    if p['j'] == 'python3':
        import warnings
        try:
            with warnings.catch_warnings(): warnings.simplefilter('ignore'); compile(p['t'], 'plik', 'exec', dont_inherit=True)
        except SyntaxError as e: return [e.lineno or 1, e.offset or 1, e.msg]
        except (ValueError, RecursionError, MemoryError): pass   # znak zerowy albo zbyt glebokie zagniezdzenie
    elif p['t'].strip():
        try: json.loads(p['t'])
        except ValueError as e: return [getattr(e, 'lineno', 1), getattr(e, 'colno', 1), getattr(e, 'msg', str(e))]
        except RecursionError: pass
    return None
def main():
    try: os.nice(8)
    except OSError: pass
    for l in sys.stdin:
        p = json.loads(l); w = None
        if p['co'] == 'podp': w = podpowiedzi(p)
        elif p['co'] == 'bledy': w = bledy(p)
        else: podpowiedzi({'t': 'import os\nos.', 'w': 2, 'k': 3})   # rozgrzewka: pierwsze pytanie wczytuje jedi
        sys.stdout.write(json.dumps({'id': p['id'], 'w': w}) + '\n'); sys.stdout.flush()
if __name__ == '__main__': main()
