#!/bin/sh
# Build the QEMU-only Aegis launch adapter; never modifies guest libraries.
set -eu
repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
work_root=${HARMATTAN_PORT_WORKSPACE:-"$repo_root/extracted/qemu-arm64-port"}
if [ -n "${HARMATTAN_PREBUILT_HELPERS:-}" ]; then
    test "$#" -eq 0 || exit 2
    exec "${HARMATTAN_PYTHON:-python3}" -B "$repo_root/scripts/harmattan-qemu/prebuilt-helpers.py" launcher
fi
cc=$(command -v "${HARMATTAN_ARMEL_CLANG:-clang}")
debugfs_bin=${HARMATTAN_DEBUGFS:-debugfs}
rootfs=${HARMATTAN_PUBLIC_ROOTFS:-"$repo_root/extracted/hybrid-pr1.3-qemu/pr1.3-rootfs-qemu-rescue.ext4"}
out="$work_root/launcher-guest"
link_root="$out/link-inputs"
test "$#" -eq 0 || exit 2
mkdir -p "$link_root"
rootfs=$(CDPATH= cd -- "$(dirname -- "$rootfs")" && pwd)/$(basename -- "$rootfs")
check_sha() {
    test "$(shasum -a 256 "$1" | cut -d ' ' -f 1)" = "$2" || {
        echo "Launcher adapter link input hash mismatch, retained: $1" >&2; exit 1;
    }
}
extract_input() {
    input_name=$1
    guest_path=$2
    expected=$3
    if [ ! -e "$link_root/$input_name" ]; then
        extract_dir=$(mktemp -d "$link_root/.extract.XXXXXX")
        (cd "$extract_dir" && "$debugfs_bin" -R "dump $guest_path $input_name" "$rootfs")
        check_sha "$extract_dir/$input_name" "$expected"
        mv -n "$extract_dir/$input_name" "$link_root/$input_name"
    fi
    check_sha "$link_root/$input_name" "$expected"
}
extract_input libc.so.6 /lib/libc-2.10.1.so 434c9ee9c201b0a3ae07ca6dbb85430719ed98f984fa75354f2210ce09dac5ae
extract_input libdl.so.2 /lib/libdl-2.10.1.so 46e89f3e896c176377ee1aca99ce27a33cc6dc3820ed6235403ed0fefe234149
extract_input libgcc_s.so.1 /lib/libgcc_s.so.1 28c37497348bd7d2c8f02ff844ff9c28ae503d0e0c9c4305f69a167ac06b7692
"$cc" --target=arm-linux-gnueabihf -mcpu=cortex-a8 -mfpu=neon -mfloat-abi=hard \
    -fuse-ld=lld -nostdlib -ffreestanding -fno-builtin -fPIC -shared -O2 -Wall -Wextra -Werror \
    -Wl,--build-id=none,--hash-style=sysv,--allow-shlib-undefined,-z,max-page-size=4096 \
    -Wl,-soname,n00-launcher-compat.so \
    "$repo_root/scripts/harmattan-qemu/launcher-compat-guest.c" \
    "$link_root/libdl.so.2" "$link_root/libc.so.6" "$link_root/libgcc_s.so.1" \
    -o "$out/n00-launcher-compat.so"
file "$out/n00-launcher-compat.so"
shasum -a 256 "$out/n00-launcher-compat.so"
