#!/usr/bin/env bash
# Run one repro on OpenSees, Strut (staged, the default) and Strut --interactive-tcl.
# Each engine runs in its own copy of the script, then the script's stdout and
# every file it wrote are printed side by side.
#
#   OPENSEES=/path/to/OpenSees STRUT=/path/to/strut ./check.sh 01-time-column.tcl
#
# Defaults: OpenSees from the Strut repo's locked install, strut on PATH.
set -uo pipefail
script="$(realpath "$1")"
opensees="${OPENSEES:-$(ls -d ~/.cache/strut/opensees/*/bin/OpenSees | head -1)}"
strut="${STRUT:-strut}"
work="$(mktemp -d)"
for mode in opensees staged live; do
  mkdir -p "$work/$mode" && cp "$script" "$work/$mode/"
  cd "$work/$mode"
  name="$(basename "$script")"
  case $mode in
    opensees) "$opensees" "$name" > stdout.txt 2>&1 ;;
    staged)   "$strut" "$name" --output . > stdout.txt 2>&1 ;;
    live)     "$strut" --interactive-tcl "$name" --output . > stdout.txt 2>&1 ;;
  esac
  echo "=== $mode (exit $?)"
  grep -a -v '^\s*$' stdout.txt | grep -av "OpenSees --\|Pacific Earthquake\|Version 3\|Copyright\|All Rights\|Disclaimer" | tail -5 | sed 's/^/  stdout| /'
  find . -type f ! -name stdout.txt ! -name "$name" | sort | while read -r f; do
    echo "  file $f:"; head -3 "$f" | sed 's/^/    /'; [ "$(wc -l < "$f")" -gt 3 ] && echo "    ... last: $(tail -1 "$f")"
  done
done
rm -rf "$work"
