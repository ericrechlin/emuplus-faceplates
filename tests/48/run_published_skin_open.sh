#!/usr/bin/env bash
# Usage: tests/48/run_published_skin_open.sh ASSETS ROMS EMU48_SOURCE
# Open every calculator of the two Emu48+ skin ZIPs through File > New, in Wine.
# ASSETS holds the ZIPs and Emu48Plus.exe; ROMS holds the ROM files named as the KML scripts expect
# (rom.38g, rom.39g, rom.48g, rom.48s, rom.49g); EMU48_SOURCE is the unpacked Emu48+ source package,
# for its RESOURCE.H. CC_WIN names the compiler for the architecture of Emu48Plus.exe (default: x86).
# The titles are divided among JOBS parts (default 4), each with its own Wine prefix.
set -euo pipefail

if (( $# != 3 )); then
    echo "Usage: $0 ASSETS ROMS EMU48_SOURCE" >&2
    exit 2
fi
assets=$(realpath "$1")
roms=$(realpath "$2")
emulator=$(realpath "$3")
test_dir=$(cd "$(dirname "$0")" && pwd)
scratch=$(mktemp -d "${TMPDIR:-/tmp}/emu48-open.XXXXXXXX")
unset TMPDIR    # Debian's and Ubuntu's Wine 9.0 crashes at its start when it is set
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
unzip -qo "$assets"/emu48plus-adaptive-skins-*.zip
unzip -qo "$assets"/emu48plus-photo-skins-*.zip
cp "$roms"/rom.* .
cp "$assets/Emu48Plus.exe" .
"${CC_WIN:-i686-w64-mingw32-gcc}" -Wall -Wextra -Werror -I"$emulator" "$test_dir/published_skin_open.c" -o published_skin_open.exe
mapfile -t titles < <(sed -n 's/^[[:space:]]*Title[[:space:]]*"\([^"]*\)".*/\1/p' ./*.kml | LC_ALL=C sort -u)
scripts=(./*.kml)
if (( ${#titles[@]} == 0 || ${#titles[@]} != ${#scripts[@]} )); then
    echo "${#scripts[@]} KML scripts have ${#titles[@]} different titles" >&2
    exit 1
fi

part() (
    export WINEPREFIX=$scratch/prefix-$1 WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml='
    trap 'wineserver -k 2>/dev/null || true; wineserver -w' EXIT
    shift
    xvfb-run -a -s '-screen 0 1800x1600x24 -dpi 96' timeout 1200 wine published_skin_open.exe "$@"
)
jobs=${JOBS:-4}
running=()
for (( n = 0; n < jobs; ++n )); do
    mine=()
    for (( i = n; i < ${#titles[@]}; i += jobs )); do mine+=("${titles[i]}"); done
    if (( ${#mine[@]} )); then
        part "$n" "${mine[@]}" > "log-$n" 2>&1 &
        running+=($!)
    fi
done
failed=0
for process in "${running[@]}"; do wait "$process" || failed=1; done
passed=$(cat log-* | tr -d '\r' | grep -c '^PASS ' || true)
if (( failed || passed != ${#titles[@]} )); then
    cat log-*
    echo "FAIL: $passed of ${#titles[@]} calculators opened"
    exit 1
fi
echo "PASS: all ${#titles[@]} calculators opened"
