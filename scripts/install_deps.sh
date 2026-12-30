#!/usr/bin/env bash
# Install ProgDrumBench dependencies into the repo (no root needed for the fallback path).
#  - Python venv at .venv with requirements.txt
#  - FluidSynth 2.4.4 CLI + FluidR3_GM.sf2 under .tools/ (gitignored)
# Strategy: use a system fluidsynth if present; otherwise download the Debian trixie .debs
# with curl and extract them locally (apt on this box cannot reach the mirror).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
TOOLS="$ROOT/.tools"
mkdir -p "$TOOLS/sf2" "$TOOLS/fluidsynth" "$TOOLS/debs"

# --- Python ---
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/pip install -q -r requirements.txt

# The rest fetches Debian amd64 .debs, so it only works on Debian/Linux.
if [ "$(uname)" = Darwin ]; then
  echo "macOS: Python deps installed; skipping FluidSynth + soundfont (Debian-only, see docs/USAGE.md)."
  echo "Tests and grading work here. To run models, copy the rendered dataset/passages/*/*.wav from a Debian build."
  exit 0
fi

# --- SoundFont: FluidR3_GM (MIT license, Debian package fluid-soundfont-gm) ---
SF2="$TOOLS/sf2/FluidR3_GM.sf2"
SF2_SHA=74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0
if [ ! -f "$SF2" ]; then
  if [ -f /usr/share/sounds/sf2/FluidR3_GM.sf2 ]; then
    cp /usr/share/sounds/sf2/FluidR3_GM.sf2 "$SF2"
  else
    curl -fsSL -o "$TOOLS/debs/sfgm.deb" \
      https://deb.debian.org/debian/pool/main/f/fluid-soundfont/fluid-soundfont-gm_3.1-5.3_all.deb
    tmp=$(mktemp -d); dpkg-deb -x "$TOOLS/debs/sfgm.deb" "$tmp"
    cp "$tmp/usr/share/sounds/sf2/FluidR3_GM.sf2" "$SF2"; rm -rf "$tmp"
  fi
fi
echo "$SF2_SHA  $SF2" | sha256sum -c - >/dev/null || echo "WARNING: soundfont sha256 differs from pinned value (renders may not be bit-identical)"

# --- FluidSynth ---
if [ ! -x "$TOOLS/fluidsynth/usr/bin/fluidsynth" ]; then
  if command -v fluidsynth >/dev/null 2>&1; then
    echo "Using system fluidsynth: $(command -v fluidsynth)"
  else
    base=https://deb.debian.org/debian/pool/main
    for u in \
      "f/fluidsynth/fluidsynth_2.4.4%2Bdfsg-1%2Bdeb13u3_amd64.deb" \
      "f/fluidsynth/libfluidsynth3_2.4.4%2Bdfsg-1%2Bdeb13u3_amd64.deb" \
      "p/pipewire/libpipewire-0.3-0t64_1.4.2-1_amd64.deb" \
      "libi/libinstpatch/libinstpatch-1.0-2_1.1.6-1%2Bb2_amd64.deb"; do
      f="$TOOLS/debs/$(basename "$u")"
      [ -f "$f" ] || curl -fsSL -o "$f" "$base/$u"
      dpkg-deb -x "$f" "$TOOLS/fluidsynth"
    done
  fi
fi
echo "Done. Check with: .venv/bin/python -m benchmark.cli doctor"
