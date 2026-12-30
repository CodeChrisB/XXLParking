#!/bin/sh
# Offline tests + VISE validator, side by side. Run from anywhere in Git Bash. Exit 0 = all good.
cd "$(dirname "$0")" || exit 1
V="$(cygpath -m "$HOME")/AppData/Local/VODKA"
SDK=${VISE_SDK:-D:/Coding/GTA6Mods/_extracted/tools/VISE-Developer-SDK-0.9.10-windows-x64/VISE-Offline-Luau-0.1.0-windows-x64}
T=$(mktemp -d)
mkdir "$T/s" "$T/t" "$T/lib" "$T/v" "$T/app"
cp scripts/*.luau "$T/s"
cp tests/*.test.luau "$T/t"
cp -r "$V/scripts/lib/." "$T/lib"
# validate only what this mod uses: its scripts + the VISE libs they need (not the whole lib: Bundle Vice has its own files)
cp scripts/*.luau "$T/v"; cp "$T/lib/menu_bridge.luau" "$T/lib/vise_test.luau" "$T/v"
LOCALAPPDATA="$(cygpath -w "$T/app")" timeout 90 "$SDK/bin/vise-mod-test.exe" "$(cygpath -m "$T/s")" --tests "$(cygpath -m "$T/t")" --lib "$(cygpath -m "$T/lib")" --natives "$V/profiles/natives.1.0.2.1.json" --seconds 3600 "$@" > "$T/1.out" 2>&1 &
a=$!
timeout 90 python -I "$V/tools/validate-luau-scripts.py" "$(cygpath -m "$T/v")" --strict > "$T/2.out" 2>&1 &
b=$!
rc=0; for p in $a $b; do wait "$p" || rc=1; done
cat "$T/1.out" "$T/2.out"; rm -rf "$T"; exit $rc
