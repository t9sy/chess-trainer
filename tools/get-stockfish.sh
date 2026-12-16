#!/usr/bin/env bash
# Downloads the latest official Stockfish binary for macOS or Linux into ./stockfish/stockfish
set -euo pipefail

cd "$(dirname "$0")/.."

os_name="$(uname -s)"
arch="$(uname -m)"
base="https://github.com/official-stockfish/Stockfish/releases/latest/download"

case "${os_name}:${arch}" in
  Darwin:arm64)
    candidates=("stockfish-macos-universal.tar.gz" "stockfish-macos-m1-apple-silicon.tar")
    ;;
  Darwin:x86_64)
    candidates=("stockfish-macos-universal.tar.gz" "stockfish-macos-x86-64-avx2.tar" "stockfish-macos-x86-64-sse41-popcnt.tar")
    ;;
  Linux:x86_64)
    candidates=("stockfish-linux-x86-64-universal.tar.gz" "stockfish-ubuntu-x86-64-avx2.tar" "stockfish-ubuntu-x86-64-sse41-popcnt.tar")
    ;;
  Linux:aarch64|Linux:arm64)
    candidates=("stockfish-linux-arm64-universal.tar.gz")
    ;;
  *)
    echo "Unsupported platform: ${os_name} ${arch}" >&2
    exit 1
    ;;
esac

rm -rf sf_archive sf_tmp stockfish
ok=0
archive=""
for name in "${candidates[@]}"; do
  echo "Downloading ${name} ..."
  if curl -fsSL "${base}/${name}" -o sf_archive; then
    archive="${name}"
    ok=1
    break
  fi
  echo "  not found, trying next"
done

if [ "$ok" -ne 1 ]; then
  echo "Stockfish download failed" >&2
  exit 1
fi

mkdir -p sf_tmp stockfish
case "${archive}" in
  *.tar.gz|*.tgz) tar -xzf sf_archive -C sf_tmp ;;
  *)              tar -xf sf_archive -C sf_tmp ;;
esac

# Copy license/readme files and the main binary (skip src/scripts/tests)
find sf_tmp -type f ! -path '*/src/*' ! -path '*/scripts/*' ! -path '*/tests/*' \
  \( -iname 'copying*' -o -iname 'authors*' -o -iname 'readme*' \) \
  -exec cp -f {} stockfish/ \;

bin_path="$(
  find sf_tmp -type f -name 'stockfish*' \
    ! -path '*/src/*' ! -path '*/scripts/*' ! -path '*/tests/*' \
    ! -name '*.txt' ! -name '*.md' ! -name '*.cpp' ! -name '*.h' ! -name '*.hpp' \
    ! -name '*.c' ! -name '*.sh' ! -name '*.py' ! -name '*.nnue' \
    -exec wc -c {} + 2>/dev/null \
  | awk '$2 != "total" {print $1, $2}' \
  | sort -rn \
  | head -n 1 \
  | awk '{$1=""; sub(/^ /, ""); print}'
)"

if [ -z "${bin_path}" ]; then
  echo "No stockfish binary found in archive" >&2
  exit 1
fi

cp -f "${bin_path}" stockfish/stockfish
chmod +x stockfish/stockfish
rm -rf sf_archive sf_tmp

v="$(printf 'uci\nquit\n' | ./stockfish/stockfish | grep -m1 '^id name' || true)"
echo "OK: ${v}"
