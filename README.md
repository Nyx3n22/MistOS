<p align="center"><img src="zdjecia/logo.svg" width="96" alt="MistOS"></p>
<h1 align="center">MistOS</h1>
<p align="center">System operacyjny na bazie Ubuntu 26.04 LTS: spokojny wygląd, gry ze Steam,<br>asystent działający bez internetu i wszystkie ustawienia w jednym miejscu.</p>
<p align="center"><b><a href="https://github.com/Nyx3n22/MistOS/releases">Pobierz MistOS</a></b></p>

![Pulpit MistOS](zdjecia/pulpit.png)

> **To wczesna wersja.** Sprawdzana głównie w maszynach wirtualnych. Zanim zainstalujesz ją na komputerze z ważnymi danymi, zrób ich kopię.

## Co jest w środku

| | |
|---|---|
| **Pulpit** | Menu Start z wyszukiwarką, pasek jak w Windows albo jak na Macu, do trzech pulpitów, jasny i ciemny wygląd, 16 motywów |
| **MistStore** | Programy i gry z Flathub, oceny, biblioteka z czasem gry i osiągnięcia |
| **MistAI** | Asystent, który działa na Twoim komputerze. Czyta pliki, ogląda zdjęcia, tworzy dokumenty i rysuje |
| **MistCode** | Edytor kodu z podpowiedziami, błędami i uruchamianiem jednym przyciskiem |
| **MistFoto** | Oglądanie i edycja zdjęć |
| **MistWeb** | Przeglądarka z blokowaniem reklam |
| **Menedżer zadań** | Procesy, wykresy i programy przy starcie (Ctrl + Shift + Esc) |
| **Skyfold** | Folder w chmurze: OneDrive, Dropbox, Nextcloud, własny serwer albo pendrive |
| **MistShield** | Antywirus na silniku ClamAV |
| **Gry** | Steam, programy z Windows przez Wine, tryb gry i nakładka z rozmową, przeglądarką i licznikiem klatek (Super + G) |

<table>
<tr><td><img src="zdjecia/menedzer.png" alt="Menedżer zadań"></td><td><img src="zdjecia/wybor.png" alt="Okno wyboru zdjęć"></td></tr>
<tr><td><img src="zdjecia/mistcode.png" alt="MistCode"></td><td><img src="zdjecia/ustawienia.png" alt="Ustawienia"></td></tr>
</table>

## Nakładka do gier

![Nakładka z rozmową nad grą](zdjecia/nakladka.png)

- **Rozmowa na Discordzie:** serwer, kanał, osoby i to, kto mówi. Z nakładki wyciszysz się, zmienisz głośność każdej osoby, przejdziesz na inny kanał albo się rozłączysz.
- **Przeglądarka i komunikator nad grą:** jeden klawisz otwiera program, ten sam klawisz wraca do gry. Okno możesz zostawić jako mały podgląd w rogu.
- **Ktoś dzwoni:** okienko nad grą i odbieranie jednym klawiszem.

Rozmowę z Discorda łączy się raz, w Ustawienia > Wydajność i gry > Rozmowy i Discord. Discord wymaga do tego własnej, darmowej aplikacji z [Developer Portal](https://discord.com/developers/applications); Ustawienia prowadzą przez to krok po kroku. Sama nakładka i programy nad grą działają bez łączenia.

## Instalacja

**1. Pobierz obie części** z [zakładki Releases](https://github.com/Nyx3n22/MistOS/releases): `MistOS-0.5-amd64.iso.001` i `.002`. GitHub nie przyjmuje plików większych niż 2 GB, dlatego obraz jest podzielony.

**2. Połącz je w jeden plik.** Najprościej programem 7-Zip: prawy przycisk na pliku `.001`, potem 7-Zip → Wypakuj tutaj. Bez 7-Zip, w wierszu polecenia w folderze z plikami:

```bat
copy /b MistOS-0.5-amd64.iso.001 + MistOS-0.5-amd64.iso.002 MistOS-0.5-amd64.iso
```

Na Linuksie i Macu: `cat MistOS-0.5-amd64.iso.00* > MistOS-0.5-amd64.iso`

**3. Uruchom.**

- **VirtualBox:** Ubuntu (64-bit), 4 GB pamięci (lepiej 8), dysk 40 GB, 128 MB pamięci wideo, włączone EFI. Akceleracja 3D nie jest potrzebna.
- **Prawdziwy komputer:** nagraj obraz na pendrive programem Rufus (tryb DD) albo balenaEtcher i wyłącz Secure Boot w BIOS-ie.

**4. Kliknij „Zainstaluj MistOS”** na pasku. Instalator prowadzi przez pięć kroków. Może zająć cały dysk albo wolne miejsce obok Windows.

### Masz już MistOS?

Pobierz `mistos-system_0.5_all.deb`, otwórz go w MistOS dwoma kliknięciami i wybierz Zainstaluj. Potem uruchom komputer ponownie.

## Skróty

| Skrót | Działanie |
|---|---|
| Windows | Start i wyszukiwarka |
| Super + I | MistAI (także z zaznaczonym tekstem) |
| Super + G | Nakładka do gier |
| Super + B / Super + K | Przeglądarka / komunikator nad grą |
| Super + C | Odbierz rozmowę |
| Ctrl + Super + M | Wycisz mikrofon |
| Ctrl + Super + K | Rozłącz się |
| Super + X | Menu systemu |
| Ctrl + Shift + Esc | Menedżer zadań |

## Budowanie

Potrzebujesz Ubuntu 24.04 lub nowszego i około 40 GB miejsca:

```bash
sudo ./build.sh
```

Opis plików, pakietu i wydawania aktualizacji: [BUDOWANIE.md](BUDOWANIE.md).

## Informacje

MistOS korzysta z pracy wielu projektów, między innymi Ubuntu, GNOME, Flatpak, llama.cpp, stable-diffusion.cpp, ClamAV, rclone i Wine. Każdy z nich ma własną licencję.

Projekt hobbystyczny, niezwiązany z Canonical, Valve, Apple ani Microsoft. Nazwy i znaki towarowe należą do ich właścicieli.

---

**English:** MistOS is a hobby Linux distribution based on Ubuntu 26.04 LTS and GNOME 50. Download both ISO parts from [Releases](https://github.com/Nyx3n22/MistOS/releases), join them with 7-Zip or `copy /b`, and boot the result in a virtual machine or from a USB stick. The system speaks English too: choose your language in the boot menu.
