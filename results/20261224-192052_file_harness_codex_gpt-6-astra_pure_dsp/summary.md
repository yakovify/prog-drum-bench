# 20261224-192052_file_harness_codex_gpt-6-astra_pure_dsp

adapter: `{"adapter": "file", "pred_dir": "/tmp/pdb_pred_codex_gpt6astra_pure_dsp", "label": "harness_codex_gpt-6-astra_pure_dsp", "track": "agent_harness", "harness": {"track": "agent_harness", "agent": "codex", "agent_version": "codex-cli 0.154.0", "model": "gpt-6-astra", "modality": "pure_dsp", "isolation": {"network_disabled": true, "sandbox_mode": "workspace-write", "transcript_audited": true, "blind_filenames": true}, "packages": ["numpy", "scipy", "librosa", "soundfile", "jsonschema"], "wall_clock_s": 380.82, "total_tokens": 1035316, "cost_usd": null, "notes": "20/20 blind pure-DSP; multi-band Butterworth + phase-coherence grid + Viterbi bar decoder", "bundle_sha256": "69d37bb2b50cbad8c224ad1388ac561defa8cc0a1d2c88f601c3e45d8c8baad7", "bench_version": "v0", "prompt_id": "progdrumbench.prompt.v0.1", "prompt_sha256": "4a5b66fa7d569c46ac716925ea6efc2ab131621732aac99f53734dca8c8ddfcf", "coverage": {"present": 20, "expected": 20, "missing": []}}}` · version `v0` · prompt `progdrumbench.prompt.v0.1` · grader `progdrumbench.grader.v0.3`

## Aggregate

| group | n | parse_ok_rate | tempo_acc1 | tempo_acc2 | meter_time_acc | meter_seq_exact | meter_change_f1 | meter_false_change | downbeat_f1 | grouping_exact | hits_macro_f1 | hits_micro_f1 | hits_strict4_micro_f1 | v0_score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all/all | 20 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.988 | 0.993 | 0.991 | 0.997 |
| full_mix/all | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.988 | 0.993 | 0.991 | 0.997 |
| full_mix/nightmare | 3 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.959 | 0.976 | 0.971 | 0.990 |
| full_mix/normal | 2 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| full_mix/prog | 5 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.998 | 1.000 |
| isolated_drums/all | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.988 | 0.993 | 0.991 | 0.997 |
| isolated_drums/nightmare | 3 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.959 | 0.976 | 0.971 | 0.990 |
| isolated_drums/normal | 2 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| isolated_drums/prog | 5 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.998 | 1.000 |

## Items

| item | parse_ok | tempo_acc1 | tempo_acc2 | meter_time_acc | meter_seq_exact | meter_change_f1 | meter_false_change | downbeat_f1 | grouping_exact | hits_macro_f1 | hits_micro_f1 | hits_strict4_micro_f1 | v0_score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| p01_44_basic/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 |
| p01_44_basic/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 |
| p02_68/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p02_68/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p03_58/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p03_58/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p04_78_322/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p04_78_322/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p05_78_223/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p05_78_223/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p06_alt_78_44/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p06_alt_78_44/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p07_98/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.992 | 1.000 |
| p07_98/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.992 | 1.000 |
| p08_118/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.889 | 0.937 | 0.930 | 0.972 |
| p08_118/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.889 | 0.937 | 0.930 | 0.972 |
| p09_1516/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p09_1516/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p10_prog_changes/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 0.987 | 0.992 | 0.984 | 0.997 |
| p10_prog_changes/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 0.987 | 0.992 | 0.984 | 0.997 |
