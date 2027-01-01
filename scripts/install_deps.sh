#!/usr/bin/env bash
# Install ProgDrumBench dependencies into the repo (no root needed for the fallback path).
#  - Python venv at .venv with requirements.txt
#  - FluidSynth 2.4.4 CLI + FluidR3_GM.sf2 under .tools/ (gitignored)
# Strategy: use a system fluidsynth if present; otherwise download the Debian trixie .debs
# with curl, check each against its pinned sha256, and extract them locally (apt on this box cannot reach the mirror).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
TOOLS="$ROOT/.tools"
DEBIAN=https://deb.debian.org/debian/pool/main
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

# Stop unless a file has the expected sha256.
verify() { # file sha256
  echo "$2  $1" | sha256sum -c --quiet - || { echo "ERROR: sha256 mismatch for $1; not installing it" >&2; return 1; }
}
# Download to a temporary name and keep the file only if its sha256 matches the pinned value.
fetch() { # url file sha256
  if [ ! -f "$2" ]; then
    curl -fsSL -o "$2.part" "$1"
    verify "$2.part" "$3" || { rm -f "$2.part"; return 1; }
    mv "$2.part" "$2"
  fi
  verify "$2" "$3"
}

# --- SoundFont: FluidR3_GM (MIT license, Debian package fluid-soundfont-gm) ---
SF2="$TOOLS/sf2/FluidR3_GM.sf2"
SF2_SHA=74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0
SYSTEM_SF2=/usr/share/sounds/sf2/FluidR3_GM.sf2
if [ ! -f "$SF2" ]; then
  if [ -f "$SYSTEM_SF2" ] && verify "$SYSTEM_SF2" "$SF2_SHA" 2>/dev/null; then
    cp "$SYSTEM_SF2" "$SF2"
  else
    fetch "$DEBIAN/f/fluid-soundfont/fluid-soundfont-gm_3.1-5.3_all.deb" "$TOOLS/debs/sfgm.deb" \
      6f531493ac4e4d9772fd96b2488ea1790af81c196135fbdd25997da0781fc60e
    tmp=$(mktemp -d); dpkg-deb -x "$TOOLS/debs/sfgm.deb" "$tmp"
    cp "$tmp/usr/share/sounds/sf2/FluidR3_GM.sf2" "$SF2"; rm -rf "$tmp"
  fi
fi
verify "$SF2" "$SF2_SHA"

# --- FluidSynth ---
if [ ! -x "$TOOLS/fluidsynth/usr/bin/fluidsynth" ]; then
  if command -v fluidsynth >/dev/null 2>&1; then
    echo "Using system fluidsynth: $(command -v fluidsynth)"
  else
    debs=()
    while read -r sha path; do
      f="$TOOLS/debs/$(basename "$path")"
      fetch "$DEBIAN/$path" "$f" "$sha"
      debs+=("$f")
    done <<'EOF'
4818a8e934edaaa702318a5f7ede9900cb1a0696d458cf7189cc1a9326842250 f/fluidsynth/fluidsynth_2.4.4%2Bdfsg-1%2Bdeb13u3_amd64.deb
9d5d4b68f02c1301dcbccaeadfe11c8b393b42641674731be0c8f2035e67f5d2 f/fluidsynth/libfluidsynth3_2.4.4%2Bdfsg-1%2Bdeb13u3_amd64.deb
68522d7dff91b0f759fe58e685e19422bc2bb43dc8d6fd41f025954da09a3d0f p/pipewire/libpipewire-0.3-0t64_1.4.2-1_amd64.deb
8ace21ac4a0e1dafdfc387eca76af16aa89956811efd4419875679daf736e8b5 libi/libinstpatch/libinstpatch-1.0-2_1.1.6-1%2Bb2_amd64.deb
EOF
    # Unpack only after every package has passed its check.
    for f in "${debs[@]}"; do dpkg-deb -x "$f" "$TOOLS/fluidsynth"; done
  fi
fi
echo "Done. Check with: .venv/bin/python -m benchmark.cli doctor"
