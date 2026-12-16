#!/usr/bin/env bash
# Download HUPD (Harvard USPTO Patent Dataset) files from Hugging Face.
# Public data, no account needed. Resumable, idempotent, checksum-verified.
#
# Usage:
#   scripts/build_data/download_hupd.sh                      # metadata + 2011 + 2012 (P1, ~10 GB)
#   scripts/build_data/download_hupd.sh -y "2004 2005 2006 2007 2008 2009 2010"   # P3's corpus years (~26 GB)
#   scripts/build_data/download_hupd.sh -d /scratch/me/hupd -y "2011"              # another folder (e.g. Izar scratch)
#   scripts/build_data/download_hupd.sh -m                   # metadata only
#
# Options:
#   -d DIR   destination folder (default: data/raw/hupd, relative to the repo root)
#   -y "..." filing years to fetch, space-separated (default: "2011 2012")
#   -m       metadata only (ignore -y)
#   -n       dry run: list what would be downloaded, download nothing
#
# Re-run it any time: finished files are verified and skipped, partial files resume.
# Never downloads all-years.tar (62 GB).

set -euo pipefail

REPO="HUPD/hupd"
BASE="https://huggingface.co/datasets/${REPO}"
API="https://huggingface.co/api/datasets/${REPO}/tree/main"
METADATA="hupd_metadata_2022-02-22.feather"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST="${ROOT}/data/raw/hupd"
YEARS="2011 2012"
META_ONLY=0
DRY=0

while getopts "d:y:mn" opt; do
  case "$opt" in
    d) DEST="$OPTARG" ;;
    y) YEARS="$OPTARG" ;;
    m) META_ONLY=1 ;;
    n) DRY=1 ;;
    *) sed -n '2,19p' "$0"; exit 1 ;;
  esac
done

for tool in curl python3 sha256sum; do
  command -v "$tool" >/dev/null || { echo "missing tool: $tool" >&2; exit 1; }
done

# Files to fetch: "path-in-repo" (year archives live under data/)
FILES=("$METADATA")
if [ "$META_ONLY" -eq 0 ]; then
  for y in $YEARS; do
    [[ "$y" =~ ^20(0[4-9]|1[0-8])$ ]] || { echo "bad year: $y (HUPD covers 2004-2018)" >&2; exit 1; }
    FILES+=("data/${y}.tar.gz")
  done
fi

# Ask the Hugging Face API for each file's size and sha256 (so we can verify downloads).
meta_json="$(mktemp)"; trap 'rm -f "$meta_json"' EXIT
{ curl -fsS -m 60 "$API"; echo; curl -fsS -m 60 "$API/data"; } > "$meta_json"

info() {  # prints "size sha256" for a repo path
  python3 -I - "$1" "$meta_json" <<'EOF'
import sys, json
path, fn = sys.argv[1], sys.argv[2]
for line in open(fn):
    line = line.strip()
    if not line: continue
    for e in json.loads(line):
        if e.get("path") == path:
            print(e.get("size"), (e.get("lfs") or {}).get("oid", "")); sys.exit(0)
sys.exit(1)
EOF
}

mkdir -p "$DEST"

# Disk check: bytes still to download vs free space (10% margin).
need=0
for f in "${FILES[@]}"; do
  read -r size _ < <(info "$f") || { echo "not found on Hugging Face: $f" >&2; exit 1; }
  have=0; [ -f "$DEST/$(basename "$f")" ] && have=$(stat -c %s "$DEST/$(basename "$f")")
  [ "$have" -lt "$size" ] && need=$((need + size - have))
done
free=$(df -B1 --output=avail "$DEST" | tail -1 | tr -d ' ')
echo "To download: $(python3 -c "print(round($need/1e9,2))") GB | free: $(python3 -c "print(round($free/1e9,1))") GB | dest: $DEST"
if [ $((need + need/10)) -gt "$free" ]; then echo "Not enough free disk space." >&2; exit 1; fi
[ "$DRY" -eq 1 ] && { printf '  %s\n' "${FILES[@]}"; exit 0; }

for f in "${FILES[@]}"; do
  out="$DEST/$(basename "$f")"
  read -r size sha < <(info "$f")
  if [ -f "$out" ] && [ "$(stat -c %s "$out")" -eq "$size" ] && echo "$sha  $out" | sha256sum -c --status 2>/dev/null; then
    echo "[ok] $(basename "$f") already complete and verified"; continue
  fi
  echo "[..] downloading $(basename "$f") ($(python3 -c "print(round($size/1e9,2))") GB)"
  curl -fL --retry 8 --retry-delay 5 --retry-all-errors -C - -o "$out" "${BASE}/resolve/main/${f}"
  if [ "$(stat -c %s "$out")" -ne "$size" ]; then echo "[!!] size mismatch for $out" >&2; exit 1; fi
  if [ -n "$sha" ]; then
    echo "$sha  $out" | sha256sum -c --status || { echo "[!!] SHA-256 mismatch for $out: delete it and re-run" >&2; exit 1; }
  fi
  echo "[ok] $(basename "$f") verified"
done
echo "Done."
