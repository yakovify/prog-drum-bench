# 20261224-192052_file_harness_antigravity_gemini-4-neon-medium_pure_dsp

adapter: `{"adapter": "file", "pred_dir": "/tmp/pdb_pred_agy_neon_medium_pure_dsp", "label": "harness_antigravity_gemini-4-neon-medium_pure_dsp", "track": "agent_harness", "harness": {"track": "agent_harness", "agent": "antigravity", "agent_version": "agy 1.6.1", "model": "gemini-4-neon-medium", "modality": "pure_dsp", "isolation": {"network_disabled": true, "sandbox_mode": "seatbelt_sandbox", "transcript_audited": true, "blind_filenames": true}, "packages": ["numpy", "scipy", "librosa", "soundfile", "jsonschema"], "wall_clock_s": 838.8, "total_tokens": 269123, "cost_usd": null, "notes": "20/20 blind pure-DSP; HPSS + STFT/highpass slot features + autocorrelation grid + 16th-note Viterbi decoder", "bundle_sha256": "b43c1d3b070157df4c17328325a6736a39e265aeec1acb4f87eef82559dd5f42", "bench_version": "v0", "prompt_id": "progdrumbench.prompt.v0.1", "prompt_sha256": "4a5b66fa7d569c46ac716925ea6efc2ab131621732aac99f53734dca8c8ddfcf", "coverage": {"present": 20, "expected": 20, "missing": []}}}` · version `v0` · prompt `progdrumbench.prompt.v0.1` · grader `progdrumbench.grader.v0.3`

## Aggregate

| group | n | parse_ok_rate | tempo_acc1 | tempo_acc2 | meter_time_acc | meter_seq_exact | meter_change_f1 | meter_false_change | downbeat_f1 | grouping_exact | hits_macro_f1 | hits_micro_f1 | hits_strict4_micro_f1 | v0_score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all/all | 20 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.997 | 0.995 | 0.943 | 0.999 |
| full_mix/all | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.996 | 0.995 | 0.942 | 0.999 |
| full_mix/nightmare | 3 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.990 | 0.988 | 0.924 | 0.998 |
| full_mix/normal | 2 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.998 | 0.995 | 0.995 | 0.999 |
| full_mix/prog | 5 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.999 | 0.931 | 1.000 |
| isolated_drums/all | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.998 | 0.996 | 0.943 | 1.000 |
| isolated_drums/nightmare | 3 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 0.996 | 0.992 | 0.929 | 0.999 |
| isolated_drums/normal | 2 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.998 | 0.995 | 0.995 | 0.999 |
| isolated_drums/prog | 5 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.999 | 0.931 | 1.000 |

## Items

| item | parse_ok | tempo_acc1 | tempo_acc2 | meter_time_acc | meter_seq_exact | meter_change_f1 | meter_false_change | downbeat_f1 | grouping_exact | hits_macro_f1 | hits_micro_f1 | hits_strict4_micro_f1 | v0_score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| p01_44_basic/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 |
| p01_44_basic/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 |
| p02_68/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.995 | 0.989 | 0.989 | 0.999 |
| p02_68/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.995 | 0.989 | 0.989 | 0.999 |
| p03_58/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p03_58/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p04_78_322/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p04_78_322/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p05_78_223/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p05_78_223/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p06_alt_78_44/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p06_alt_78_44/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p07_98/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.998 | 0.996 | 0.656 | 1.000 |
| p07_98/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.998 | 0.996 | 0.656 | 1.000 |
| p08_118/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.931 | 1.000 |
| p08_118/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.995 | 0.997 | 0.927 | 0.999 |
| p09_1516/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.991 | 0.983 | 0.983 | 0.998 |
| p09_1516/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 0.991 | 0.983 | 0.983 | 0.998 |
| p10_prog_changes/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 0.996 | 0.992 | 0.872 | 0.999 |
| p10_prog_changes/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 0.983 | 0.984 | 0.863 | 0.997 |
