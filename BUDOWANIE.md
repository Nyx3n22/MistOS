# Budowanie i zmienianie MistOS

## Obraz ISO

Na Ubuntu 24.04 lub nowszym (około 40 GB miejsca, internet):

```bash
sudo ./build.sh              # wszystko od zera
sudo SZYBKO=1 ./build.sh     # po zmianach w plikach, dużo szybciej
```

Wynik: `MistOS-WERSJA-amd64.iso`. Sam obraz (start w UEFI, także z Secure Boot, i w BIOS) składa `obraz.sh`; Secure Boot działa dzięki podpisanym plikom shim i GRUB z Ubuntu. Wersję ustawia zmienna `VERSION` w `build.sh`, a opis zmian plik `pakiet/nowosci-WERSJA`.

## Sam pakiet z systemem MistOS

Wygląd i programy MistOS są jednym pakietem `mistos-system`, który da się zainstalować na działającym systemie:

```bash
./pakiet.sh 0.6 wynik "$(cat pakiet/nowosci-0.6)"
```

Budowanie zatrzyma się, jeśli brakuje któregoś pliku z listy `pakiet/musi-byc`. Gdy istnieje klucz `klucz/aktualizacje.key` (Ed25519), powstaje też podpisany plik `.mistos` dla MistUpdate.

> Klucza prywatnego nigdy nie dodawaj do repozytorium. Kto go ma, może podpisać „aktualizację” dla wszystkich użytkowników.

## Co gdzie leży

| Co | Gdzie |
|---|---|
| Lista programów | `packages.list` |
| Programy MistOS (Python, GTK 4) | `rootfs-overlay/usr/share/mistos/` |
| Pulpit, menu Start, pasek, nakładka | `rootfs-overlay/usr/share/gnome-shell/extensions/mistos@mistos.pl/` |
| Pomocnicze programy i usługi | `rootfs-overlay/usr/lib/mistos/` |
| Domyślne ustawienia | `rootfs-overlay/usr/share/glib-2.0/schemas/` |
| Dodatek do Plików (C) | `nautilus/`, budowanie: `nautilus/zbuduj.sh KATALOG_NAGLOWKOW` |
| Ikony, tapety, ekran ładowania | `grafika/` |
| Instalator i nośnik live | `tylko-live/` |
| Skrypty pakietu | `pakiet/`, `pakiet.sh` |

### Najważniejsze pliki programów

| Program | Pliki |
|---|---|
| Ustawienia i MistUpdate | `centrum.py`, `panele.py`, `personalizacja.py` |
| MistStore | `sklep.py`, `sklep_*.py`, `oceny.py`, `profil.py` |
| Ustawienia: urządzenia, sieć, konta i skróty | `panele_wiecej.py`, `klawisze.py`, `konto*.py` |
| MistAI | `mistai.py`, `silnik_ai.py`, `zalaczniki.py`, `obrazy.py` |
| MistCode | `kod.py`, `kod_*.py`; podpowiedzi i błędy liczy osobny proces `kod_pomoc.py` |
| Menedżer zadań | `zadania.py`, pomiary w `zadania_dane.py` |
| Okno wyboru plików | `wybor.py`; dla innych programów portal `wybor_portal.py` |
| Właściwości | `wlasciwosci.py`, `wlasc_*.py`, `plik_*.py` |
| Terminal | `terminal.py`, `terminal_motywy.py`, `terminal.bash`, `/usr/bin/mist`, spis poleceń `polecenia.py` |
| Menedżer urządzeń, Kosz | `urzadzenia*.py`, `kosz.py` |
| MistWeb, MistFoto, Skyfold | `mistweb*.py`, `foto*.py`, `skyfold*.py` |
| Wspólny wygląd | `styl.py`, `wspolne.py` |
| Teksty po angielsku | `tlumaczenia.py` |

## Kanał aktualizacji

MistUpdate może sam pobierać nowe wersje z podpisanego kanału. Bez tej konfiguracji pobiera tylko aktualizacje Ubuntu i programów.

1. `sudo apt install apt-utils gnupg git`, potem `./wydaj.sh klucz`. Zrób kopię klucza z `~/.gnupg`.
2. Utwórz publiczne repozytorium na aktualizacje i włącz w nim GitHub Pages.
3. Wpisz jego adres w `kanal/kanal.conf` i zbuduj obraz od nowa.
4. Każde kolejne wydanie: `./wydaj.sh 0.6 "Co nowego"`.

## Jak to działa w środku

- **MistAI** działa lokalnie (llama.cpp) w grupie `mistai.slice`, która dostaje tylko wolny procesor. Obrazy rysuje stable-diffusion.cpp.
- **Skyfold** używa rclone. MistOS nie ma własnych serwerów. Usunięte i zmienione pliki zostają 30 dni w `~/.local/share/mistos/skyfold/wersje`.
- **MistAccount** szyfruje kopię ustawień hasłem konta (AES-256-GCM, klucz ze scrypt). Bez hasła nie da się jej odzyskać.
- **Zwykły Terminal** ma ograniczone sudo: tylko instalowanie, usuwanie i aktualizacja programów. Pełne uprawnienia daje Terminal (Administrator).
- **MistShield** skanuje na żądanie silnikiem ClamAV.
