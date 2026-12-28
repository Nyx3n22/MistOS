#!/usr/bin/env bash
# Z gotowego katalogu work/iso i systemu work/root robi plik ISO, ktory startuje z plyty i z pendrive'a:
# w UEFI (takze z wlaczonym Secure Boot, bo shim, GRUB i jadro sa podpisane) oraz w starym BIOS-ie.
# Uzycie: ./obraz.sh ROOT ISO PLIK_WYJSCIOWY
set -euo pipefail
ROOT=${1:?}; ISO=${2:?}; OUT=${3:?}; T=$(mktemp -d); trap 'rm -rf --one-file-system "${T:?}"' EXIT
GR=$ROOT/usr/lib/grub; SHIM=$ROOT/usr/lib/shim
for p in "$GR/x86_64-efi-signed/gcdx64.efi.signed" "$SHIM/shimx64.efi.signed.latest" "$SHIM/mmx64.efi" "$GR/i386-pc/boot_hybrid.img" "$GR/x86_64-efi/all_video.mod"; do [[ -s $p ]] || { echo "BLAD: brakuje $p (paczki shim-signed, grub-efi-amd64-signed, grub-pc-bin)"; exit 1; }; done

# moduly GRUB-a tej samej wersji co podpisany GRUB
for a in i386-pc x86_64-efi; do rm -rf "${ISO:?}/boot/grub/$a"; mkdir -p "$ISO/boot/grub/$a"; cp "$GR/$a/"*.mod "$GR/$a/"*.lst "$ISO/boot/grub/$a/"; done
# stary BIOS: ten sam obraz sluzy plycie (El Torito) i pendrive'owi (MBR)
chroot "$ROOT" grub-mkimage -O i386-pc-eltorito -d /usr/lib/grub/i386-pc -p /boot/grub -o /tmp/eltorito.img biosdisk iso9660
mv "$ROOT/tmp/eltorito.img" "$ISO/boot/grub/i386-pc/eltorito.img"
# UEFI: shim (podpisany przez Microsoft) uruchamia GRUB podpisany przez Canonical. Pliki leza tez wprost na nosniku, dla programow, ktore kopiuja zawartosc ISO na pendrive
mkdir -p "$ISO/EFI/BOOT"
cp "$SHIM/shimx64.efi.signed.latest" "$ISO/EFI/BOOT/BOOTX64.EFI"; cp "$GR/x86_64-efi-signed/gcdx64.efi.signed" "$ISO/EFI/BOOT/grubx64.efi"; cp "$SHIM/mmx64.efi" "$ISO/EFI/BOOT/mmx64.efi"
truncate -s 8M "$T/efi.img"; mkfs.vfat -F 12 -n MISTOSEFI "$T/efi.img" >/dev/null
mmd -i "$T/efi.img" ::/EFI ::/EFI/BOOT; mcopy -i "$T/efi.img" "$ISO/EFI/BOOT/"* ::/EFI/BOOT/

# sumy kontrolne dla testu nosnika (casper-md5check); eltorito.img zmienia sie przy zapisie, wiec go pomijamy
(cd "$ISO" && rm -f md5sum.txt && find . -type f ! -name md5sum.txt ! -name eltorito.img -print0 | sort -z | xargs -0 md5sum > "$T/md5" && mv "$T/md5" md5sum.txt)

rm -f "$OUT"
xorriso -as mkisofs -quiet -r -V MISTOS -J -joliet-long -l -iso-level 3 -o "$OUT" \
    --grub2-mbr "$GR/i386-pc/boot_hybrid.img" --protective-msdos-label -partition_cyl_align off -partition_offset 16 --mbr-force-bootable \
    -append_partition 2 28732ac11ff8d211ba4b00a0c93ec93b "$T/efi.img" -appended_part_as_gpt -iso_mbr_part_type a2a0d0ebe5b9334487c068b6b72699c7 \
    -c boot.catalog -b boot/grub/i386-pc/eltorito.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
    -eltorito-alt-boot -e '--interval:appended_partition_2:::' -no-emul-boot "$ISO"
(cd "$(dirname "$OUT")" && sha256sum "${OUT##*/}" > "${OUT##*/}.sha256")
echo "Gotowe: $OUT"
