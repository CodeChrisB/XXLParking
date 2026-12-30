#!/bin/sh
# Copies the script into VODKA (hot-reloads in a running game). Run tests first: sh test.sh
cd "$(dirname "$0")" || exit 1
sh test.sh || exit 1
D="$HOME/AppData/Local/VODKA"
put() { cmp -s "$1" "$2" || cp "$1" "$2"; cmp "$1" "$2"; }
put scripts/parking_garage.luau "$D/scripts/parking_garage.luau" && echo DEPLOYED
