#!/usr/bin/env bash
# Wydawanie aktualizacji MistOS.
#   ./wydaj.sh klucz                      raz, przed zbudowaniem ISO: tworzy klucz podpisu
#   ./wydaj.sh 0.3 "Co nowego w wersji"   buduje, podpisuje i publikuje aktualizacje
# Klucz prywatny zostaje w ~/.gnupg na Twoim komputerze. Zrob jego kopie i nikomu go nie dawaj:
# kto go ma, moze wydac "aktualizacje" wszystkim uzytkownikom.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
NAZWA="MistOS aktualizacje"
command -v apt-ftparchive >/dev/null || { echo "Brakuje apt-utils: sudo apt install apt-utils gnupg git"; exit 1; }

if [[ ${1:-} == klucz ]]; then
    gpg --list-secret-keys "$NAZWA" >/dev/null 2>&1 || gpg --quick-generate-key "$NAZWA" rsa4096 sign never
    gpg --export "$NAZWA" > kanal/mistos.gpg
    echo "Gotowe: kanal/mistos.gpg. Wpisz jeszcze ADRES w kanal/kanal.conf i zbuduj ISO."
    exit 0
fi

WERSJA=${1:?podaj wersje, np. ./wydaj.sh 0.3 \"Co nowego\"}; NOWOSCI=${2:?podaj opis zmian w cudzyslowie}
# shellcheck source=/dev/null
. kanal/kanal.conf
[[ -n ${ADRES:-} && -s kanal/mistos.gpg ]] || { echo "Najpierw: ./wydaj.sh klucz oraz ADRES w kanal/kanal.conf"; exit 1; }
mkdir -p kanal/repo
STARA=$(find kanal/repo -maxdepth 1 -name 'mistos-system_*_all.deb' -printf '%f\n' | sed 's/^mistos-system_//; s/_all\.deb$//' | sort -V | tail -1)
if [[ -n $STARA ]] && dpkg --compare-versions "$WERSJA" le "$STARA"; then echo "Wersja musi byc wyzsza niz ostatnia ($STARA)."; exit 1; fi

./pakiet.sh "$WERSJA" kanal/repo "$NOWOSCI"
cd kanal/repo
# zostaja dwie najnowsze wersje
find . -maxdepth 1 -name 'mistos-system_*_all.deb' -printf '%f\n' | sort -V | head -n -2 | while read -r p; do rm -f -- "./$p"; done
apt-ftparchive packages . > Packages; gzip -9kf Packages
apt-ftparchive -o APT::FTPArchive::Release::Origin=MistOS -o APT::FTPArchive::Release::Label=MistOS -o APT::FTPArchive::Release::Suite=stable release . > /tmp/Release.$$
mv /tmp/Release.$$ Release
gpg --batch --yes --local-user "$NAZWA" --clearsign -o InRelease Release
gpg --batch --yes --local-user "$NAZWA" -abs -o Release.gpg Release
echo "Podpisano wersje $WERSJA."
if [[ -d .git ]]; then
    git add -A && git commit -qm "MistOS $WERSJA" && git push && echo "Opublikowano. Uzytkownicy zobacza ja w MistUpdate."
else
    echo "Wyslij zawartosc kanal/repo na $ADRES (instrukcja w README, sekcja Wydawanie aktualizacji)."
fi
