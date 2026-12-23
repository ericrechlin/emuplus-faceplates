#!/usr/bin/env bash
# Usage: tests/42/run_published_skin_open.sh ASSETS ROMS EMU42_SOURCE
# ASSETS holds the two skin ZIPs and Emu42Plus.exe (or x86/ or x64/ or both, with one each);
# EMU42_SOURCE is the unpacked Emu42+ source package, for its RESOURCE.H.
# PUBLISHED_SKIN_WINE may name a launcher that runs the driver and its arguments
# in a private prefix using WINEARCH and the extracted files in the current directory.
set -euo pipefail

if (( $# != 3 )); then
    echo "Usage: $0 ASSETS ROMS EMU42_SOURCE" >&2
    exit 2
fi
assets=$(realpath "$1")
roms=$(realpath "$2")
emulator=$(realpath "$3")
test_dir=$(cd "$(dirname "$0")" && pwd)
scratch=$(mktemp -d "${PUBLISHED_SKIN_TMPDIR:-${TMPDIR:-/tmp}}/emu42-open.XXXXXXXX")
unset TMPDIR    # Debian's and Ubuntu's Wine 9.0 crashes at its start when it is set
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
unzip -qo "$assets"/emu42plus-adaptive-skins-*.zip
unzip -qo "$assets"/emu42plus-photo-skins-*.zip
cp "$roms"/*.ROM .
mapfile -t titles < <(sed -n 's/^[[:space:]]*Title[[:space:]]*"\([^"]*\)".*/\1/p' ./*.kml | LC_ALL=C sort -u)
photos=()
for title in "${titles[@]}"; do
    if [[ $title == *', Photo' ]]; then photos+=("$title"); fi
done
if (( ${#titles[@]} != 97 || ${#photos[@]} != 15 )); then
    echo "Expected 97 distinct KML titles, including 15 Photo entries" >&2
    exit 1
fi

run_arch() (
    local exe=$1 compiler=$2
    export WINEARCH=$3 WINEPREFIX=$scratch/prefix-$3 WINEDEBUG=-all
    export WINEDLLOVERRIDES='mscoree,mshtml='
    cp "$exe" Emu42Plus.exe
    "$compiler" -Wall -Wextra -Werror -I"$emulator" "$test_dir/published_skin_open.c" -o published_skin_open.exe
    if [[ -n ${PUBLISHED_SKIN_WINE:-} ]]; then
        "$PUBLISHED_SKIN_WINE" "$scratch/published_skin_open.exe" "${titles[@]}"
        "$PUBLISHED_SKIN_WINE" "$scratch/published_skin_open.exe" --photo-windows "${photos[@]}"
    else
        trap 'wineserver -k 2>/dev/null || true; wineserver -w' EXIT
        local launcher=(xvfb-run -a -s '-screen 0 1800x1600x24 -dpi 96' timeout 1200 wine)
        "${launcher[@]}" published_skin_open.exe "${titles[@]}"
        "${launcher[@]}" published_skin_open.exe --photo-windows "${photos[@]}"
    fi
)
if [[ -f $assets/Emu42Plus.exe ]]; then
    run_arch "$assets/Emu42Plus.exe" "${CC_WIN32:-i686-w64-mingw32-gcc}" win32
else
    if [[ -f $assets/x86/Emu42Plus.exe ]]; then
        run_arch "$assets/x86/Emu42Plus.exe" "${CC_WIN32:-i686-w64-mingw32-gcc}" win32
    fi
    if [[ -f $assets/x64/Emu42Plus.exe ]]; then
        run_arch "$assets/x64/Emu42Plus.exe" "${CC_WIN64:-x86_64-w64-mingw32-gcc}" win64
    fi
fi
