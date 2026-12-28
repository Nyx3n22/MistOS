#!/usr/bin/env bash
# Buduje MistOS (baza: Ubuntu 26.04 LTS "resolute") jako obraz ISO live z instalatorem.
# Uzycie (Ubuntu 24.04+, ok. 40 GB wolnego miejsca):  sudo ./build.sh
# Po zmianie listy programow lub wygladu szybciej:     sudo SZYBKO=1 ./build.sh
# (uzywa systemu z poprzedniego budowania zamiast pobierac wszystko od nowa)
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
[[ $EUID -eq 0 ]] || { echo "Uruchom przez sudo."; exit 1; }

SUITE=resolute
MIRROR=${MIRROR:-http://archive.ubuntu.com/ubuntu}
VERSION=0.4.2
HERE=$(pwd -P)
ROOT=$HERE/work/root
ISO=$HERE/work/iso
OUT=$HERE/MistOS-$VERSION-amd64.iso

apt-get install -y debootstrap squashfs-tools xorriso grub-pc-bin grub-efi-amd64-bin grub-common mtools python3
[[ -e /usr/share/debootstrap/scripts/$SUITE ]] || ln -s gutsy "/usr/share/debootstrap/scripts/$SUITE"

umount_all() { for m in dev/pts dev proc sys run; do if mountpoint -q "$ROOT/$m"; then umount -l "$ROOT/$m"; fi; done; }
trap umount_all EXIT
umount_all
# nie kasuj, dopoki cokolwiek jest jeszcze podmontowane pod work/
if grep -q " $HERE/work/" /proc/mounts; then echo "Cos jest podmontowane w work/ - przerywam."; exit 1; fi
if [[ ${SZYBKO:-0} == 1 && -e $ROOT/usr/bin/apt-get ]]; then
    rm -rf --one-file-system "${ISO:?}"
else
    rm -rf --one-file-system "${ROOT:?}" "${ISO:?}"
fi
mkdir -p "$ROOT" "$ISO/casper" "$ISO/boot/grub" "$ISO/.disk"
echo "MistOS $VERSION amd64" > "$ISO/.disk/info"

[[ -e $ROOT/usr/bin/apt-get ]] || debootstrap --arch=amd64 --variant=minbase "$SUITE" "$ROOT" "$MIRROR"

cat > "$ROOT/etc/apt/sources.list" <<SRC
deb $MIRROR $SUITE main universe multiverse restricted
deb $MIRROR $SUITE-updates main universe multiverse restricted
deb http://security.ubuntu.com/ubuntu $SUITE-security main universe multiverse restricted
SRC

mount --bind /dev "$ROOT/dev"
mount --bind /dev/pts "$ROOT/dev/pts"
mount -t proc proc "$ROOT/proc"
mount -t sysfs sys "$ROOT/sys"
mount -t tmpfs tmpfs "$ROOT/run"
cp --remove-destination /etc/resolv.conf "$ROOT/etc/resolv.conf"
printf '#!/bin/sh\nexit 101\n' > "$ROOT/usr/sbin/policy-rc.d"; chmod +x "$ROOT/usr/sbin/policy-rc.d"

in_root() {
    chroot "$ROOT" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root \
        DEBIAN_FRONTEND=noninteractive "$@"
}
cp packages.list chroot-setup.sh "$ROOT/tmp/"
echo "$VERSION" > "$ROOT/tmp/wersja"
in_root bash /tmp/chroot-setup.sh pakiety
# wyglad i narzedzia MistOS sa pakietem, zeby dalo sie je pozniej aktualizowac (MistUpdate)
rm -f "$ROOT"/tmp/mistos-system_*.deb   # stara paczka obok nowej sprawia, ze apt nie instaluje zadnej
./pakiet.sh "$VERSION" "$ROOT/tmp" "$(cat pakiet/nowosci-$VERSION 2>/dev/null || echo "MistOS $VERSION")"
in_root bash /tmp/chroot-setup.sh mistos
# kontrola: w obrazie musza byc dokladnie te pliki, ktore sa w projekcie
for k in usr/share/gnome-shell/extensions/mistos@mistos.pl usr/share/mistos usr/bin usr/lib/mistos usr/share/polkit-1/actions; do
    (cd rootfs-overlay && find "$k" -type f ! -path '*__pycache__*') | while read -r f; do cmp -s "rootfs-overlay/$f" "$ROOT/$f" || { echo "BLAD: w obrazie jest inna wersja pliku $f"; exit 1; }; done
done
cp -a --no-preserve=ownership tylko-live/. "$ROOT/"; sed -i "s/@WERSJA@/$VERSION/g" "$ROOT/etc/calamares/branding/mistos/branding.desc"; chmod 755 "$ROOT/usr/bin/mistos-instalator" "$ROOT/usr/bin/mistos-calamares" "$ROOT/usr/local/sbin/locale-gen" "$ROOT/usr/lib/mistos/rozgrzewka" "$ROOT/usr/share/initramfs-tools/scripts/init-top/mistos-jezyk"
in_root bash /tmp/chroot-setup.sh konfiguracja

rm -f "${ROOT:?}/tmp/packages.list" "${ROOT:?}/tmp/chroot-setup.sh" "${ROOT:?}/tmp/wersja" "${ROOT:?}/usr/sbin/policy-rc.d"
in_root apt-get clean
: > "$ROOT/etc/machine-id"
umount_all
ln -sf ../run/systemd/resolve/stub-resolv.conf "$ROOT/etc/resolv.conf"

cp "$(find "$ROOT/boot" -name 'vmlinuz-*' | sort -V | tail -1)" "$ISO/casper/vmlinuz"
cp "$(find "$ROOT/boot" -name 'initrd.img-*' | sort -V | tail -1)" "$ISO/casper/initrd"
mksquashfs "$ROOT" "$ISO/casper/filesystem.squashfs" -comp zstd -noappend -no-progress -mem 1G -wildcards \
    -e 'var/lib/apt/lists/*' 'var/cache/apt/*.bin' 'tmp/*' 'usr/share/mistos/__pycache__'
du -sx --block-size=1 "$ROOT" | cut -f1 > "$ISO/casper/filesystem.size"

mkdir -p "$ISO/boot/grub/mistos" "$ISO/boot/grub/fonts"
cp -r grafika/grub/icons grafika/grub/*.png grafika/grub/theme.txt grafika/grub/ubuntu.pf2 "$ISO/boot/grub/mistos/"
cp /usr/share/grub/unicode.pf2 "$ISO/boot/grub/fonts/"
python3 grafika/grub/grub-cfg.py > "$ISO/boot/grub/grub.cfg"

# sumy kontrolne dla testu nosnika przy starcie (casper-md5check)
(cd "$ISO" && find . -type f ! -name md5sum.txt -print0 | sort -z | xargs -0 md5sum > "$HERE/work/md5sum.txt" && mv "$HERE/work/md5sum.txt" .)

grub-mkrescue -o "$HERE/work/nowy.iso" "$ISO" -- -volid MISTOS
mv "$HERE/work/nowy.iso" "$OUT"
(cd "$HERE" && sha256sum "${OUT##*/}" > "$OUT.sha256")
echo "Gotowe: $OUT"
