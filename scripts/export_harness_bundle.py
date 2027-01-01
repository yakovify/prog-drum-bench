#!/usr/bin/env python3
"""Export, audit, and import isolated agent-harness bundles for ProgDrumBench.

Examples:
  # Export a clean blind bundle + isolated DSP venv (mapping written OUTSIDE bundle):
  .venv/bin/python scripts/export_harness_bundle.py export /tmp/pdb_codex \\
      --mapping-out /tmp/pdb_codex.mapping.json --modality pure_dsp --setup-venv

  # Audit a bundle for zero ground-truth / repo leakage:
  .venv/bin/python scripts/export_harness_bundle.py audit /tmp/pdb_codex

  # Demap blind predictions + record telemetry ready for `--model file`:
  .venv/bin/python scripts/export_harness_bundle.py import /tmp/pdb_codex/predictions \\
      --mapping /tmp/pdb_codex.mapping.json --out /tmp/pdb_codex_demapped \\
      --agent codex --agent-version "codex-cli 0.2.0" --model gpt-5.4 \\
      --modality pure_dsp --wall-clock-s 420
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark.harness import (  # noqa: E402
    DEFAULT_SEED,
    VALID_MODALITIES,
    audit_bundle,
    export_bundle,
    import_predictions,
)
from benchmark.safe_read import UnsafeFile  # noqa: E402
from benchmark.versions import DEFAULT_VERSION, VERSIONS  # noqa: E402

DSP_PACKAGES = ("numpy", "scipy", "librosa", "soundfile", "jsonschema")


def _setup_bundle_venv(bundle_dir: Path) -> list[str]:
    """Create a clean Python venv inside `bundle_dir/.venv` containing only DSP packages."""
    venv_dir = bundle_dir / ".venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)
    pip = venv_dir / "bin" / "pip"
    subprocess.run([str(pip), "install", "--quiet", *DSP_PACKAGES], check=True)
    return list(DSP_PACKAGES)


def cmd_export(args: argparse.Namespace) -> int:
    bundle_dir = Path(args.bundle_dir).resolve()
    mapping_out = Path(args.mapping_out).resolve() if args.mapping_out else bundle_dir.with_suffix(".mapping.json")
    blind = not args.no_blind

    mapping = export_bundle(
        bundle_dir,
        mapping_out,
        seed=args.seed,
        blind=blind,
        modality=args.modality,
        version=args.bench_version,
        force=args.force,
        has_venv=args.setup_venv,
    )
    if args.setup_venv:
        pkgs = _setup_bundle_venv(bundle_dir)
        # Re-run audit after venv creation to confirm no repo packages leaked
        violations = audit_bundle(bundle_dir, blind=blind, version=args.bench_version, allow_predictions=False)
        if violations:
            print("FAIL: post-venv audit failed:\n- " + "\n- ".join(violations), file=sys.stderr)
            return 1
        print(f"venv: {bundle_dir / '.venv'} ({', '.join(pkgs)})")

    print(f"exported bundle: {bundle_dir}")
    print(f"private mapping: {mapping_out}  (keep OUTSIDE bundle)")
    print(f"bundle_sha256:   {mapping['bundle_sha256']}")
    print(f"mode:            blind={blind}, modality={args.modality}, clips={len(mapping['clips'])}")
    print("audit:           PASS (zero leakage)")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    violations = audit_bundle(
        Path(args.bundle_dir),
        blind=not args.no_blind,
        version=args.bench_version,
        allow_predictions=args.allow_predictions,
    )
    if violations:
        print("FAIL:")
        for v in violations:
            print(f"  - {v}")
        return 1
    print(f"PASS: {Path(args.bundle_dir).resolve()} (zero leakage)")
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    meta = {
        "agent": args.agent,
        "agent_version": args.agent_version,
        "model": args.model,
        "modality": args.modality,
        "isolation": {
            "network_disabled": not args.network_enabled,
            "sandbox_mode": args.sandbox_mode,
            "transcript_audited": args.transcript_audited,
        },
        "packages": args.packages.split(",") if args.packages else list(DSP_PACKAGES),
        "wall_clock_s": args.wall_clock_s,
        "total_tokens": args.total_tokens,
        "cost_usd": args.cost_usd,
        "notes": args.notes,
    }
    try:
        res = import_predictions(
            Path(args.predictions_dir),
            Path(args.mapping),
            Path(args.out),
            meta=meta,
        )
    except UnsafeFile as error:
        print(f"FAIL: {error}. Nothing was imported.", file=sys.stderr)
        return 1
    cov = res["coverage"]
    print(f"demapped: {cov['present']}/{cov['expected']} predictions -> {res['out_dir']}")
    if cov["missing"]:
        print(f"missing:  {', '.join(cov['missing'])}")
    label_model = (args.model or "default").replace("/", "-").replace(":", "-").replace(" ", "-")
    suggested_label = args.label or f"harness_{args.agent}_{label_model}_{args.modality}"
    print("\nScore with:")
    print(f"  .venv/bin/python -m benchmark.cli run --model file --pred-dir {res['out_dir']} --label {suggested_label}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export", help="Create an isolated harness bundle")
    p_exp.add_argument("bundle_dir", help="Destination directory for the isolated bundle")
    p_exp.add_argument("--mapping-out", help="Path for private clip->passage mapping JSON (must be OUTSIDE bundle)")
    p_exp.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Shuffle seed for blind filenames")
    p_exp.add_argument("--no-blind", action="store_true", help="Keep <passage_id>__<condition>.wav names (NOT recommended)")
    p_exp.add_argument("--modality", default="pure_dsp", choices=VALID_MODALITIES)
    p_exp.add_argument("--bench-version", default=DEFAULT_VERSION, choices=list(VERSIONS))
    p_exp.add_argument("--setup-venv", action="store_true", help="Install isolated DSP-only .venv inside the bundle")
    p_exp.add_argument("--force", action="store_true", help="Overwrite existing bundle_dir")
    p_exp.set_defaults(func=cmd_export)

    p_aud = sub.add_parser("audit", help="Verify a bundle has zero ground-truth or repo leakage")
    p_aud.add_argument("bundle_dir")
    p_aud.add_argument("--no-blind", action="store_true")
    p_aud.add_argument("--bench-version", default=DEFAULT_VERSION, choices=list(VERSIONS))
    p_aud.add_argument("--allow-predictions", action="store_true", help="Allow populated predictions/ dir")
    p_aud.set_defaults(func=cmd_audit)

    p_imp = sub.add_parser("import", help="Demap blind predictions and write harness_meta.json")
    p_imp.add_argument("predictions_dir", help="Path to <bundle>/predictions")
    p_imp.add_argument("--mapping", required=True, help="Path to private mapping JSON from export")
    p_imp.add_argument("--out", required=True, help="Output directory for demapped <passage>__<condition>.json files")
    p_imp.add_argument("--agent", required=True, help="Harness name (e.g. codex, claude, antigravity)")
    p_imp.add_argument("--agent-version", help="CLI / harness version string")
    p_imp.add_argument("--model", required=True, help="Underlying model id")
    p_imp.add_argument("--modality", default="pure_dsp", choices=VALID_MODALITIES)
    p_imp.add_argument("--sandbox-mode", default="os_sandbox", help="Isolation mechanism (e.g. os_sandbox, docker)")
    p_imp.add_argument("--network-enabled", action="store_true", help="Set only if agent shell had network access")
    p_imp.add_argument("--transcript-audited", action="store_true", help="Transcript verified zero reads outside bundle")
    p_imp.add_argument("--packages", help="Comma-separated available DSP packages")
    p_imp.add_argument("--wall-clock-s", type=float, help="Total wall-clock runtime in seconds")
    p_imp.add_argument("--total-tokens", type=int, help="Total tokens reported by harness, if available")
    p_imp.add_argument("--cost-usd", type=float, help="Total cost in USD, if reported")
    p_imp.add_argument("--label", help="Suggested --label for scoring command")
    p_imp.add_argument("--notes", help="Free-form notes about the run")
    p_imp.set_defaults(func=cmd_import)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
