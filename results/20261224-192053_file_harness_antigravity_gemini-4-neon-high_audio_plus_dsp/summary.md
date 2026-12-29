# 20261224-192053_file_harness_antigravity_gemini-4-neon-high_audio_plus_dsp

adapter: `{"adapter": "file", "pred_dir": "/tmp/pdb_pred_agy_neon_high_audio_plus_dsp", "label": "harness_antigravity_gemini-4-neon-high_audio_plus_dsp", "track": "agent_harness", "harness": {"track": "agent_harness", "agent": "antigravity", "agent_version": "agy 1.6.1", "model": "gemini-4-neon-high", "modality": "audio_plus_dsp", "isolation": {"network_disabled": true, "sandbox_mode": "seatbelt_sandbox", "transcript_audited": true, "blind_filenames": true}, "packages": ["numpy", "scipy", "librosa", "soundfile", "jsonschema"], "wall_clock_s": 1203.97, "total_tokens": 156806, "cost_usd": null, "notes": "9/20 completed before 20m cap (8/9 scored 1.000, p02_68 iso 0.500); native WAV listening + per-clip subagents + DSP", "bundle_sha256": "b90ea7002d9d110e63b96c20dc9c6ac305cbb4caaca3ef8becc234bb4489a393", "bench_version": "v0", "prompt_id": "progdrumbench.prompt.v0.1", "prompt_sha256": "4a5b66fa7d569c46ac716925ea6efc2ab131621732aac99f53734dca8c8ddfcf", "coverage": {"present": 9, "expected": 20, "missing": ["clip_09 (p02_68__full_mix.json)", "clip_11 (p08_118__isolated_drums.json)", "clip_12 (p07_98__full_mix.json)", "clip_13 (p04_78_322__full_mix.json)", "clip_14 (p01_44_basic__isolated_drums.json)", "clip_15 (p04_78_322__isolated_drums.json)", "clip_16 (p01_44_basic__full_mix.json)", "clip_17 (p09_1516__isolated_drums.json)", "clip_18 (p10_prog_changes__full_mix.json)", "clip_19 (p06_alt_78_44__full_mix.json)", "clip_20 (p08_118__full_mix.json)"]}}}` · version `v0` · prompt `progdrumbench.prompt.v0.1` · grader `progdrumbench.grader.v0.3`

## Aggregate

| group | n | parse_ok_rate | tempo_acc1 | tempo_acc2 | meter_time_acc | meter_seq_exact | meter_change_f1 | meter_false_change | downbeat_f1 | grouping_exact | hits_macro_f1 | hits_micro_f1 | hits_strict4_micro_f1 | v0_score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all/all | 20 | 0.450 | 0.450 | 0.450 | 0.400 | 0.400 | 0.500 | 0.000 | 0.433 | 0.444 | 0.450 | 0.450 | 0.450 | 0.425 |
| full_mix/all | 10 | 0.300 | 0.300 | 0.300 | 0.300 | 0.300 | 0.000 | 0.000 | 0.300 | 0.333 | 0.300 | 0.300 | 0.300 | 0.300 |
| full_mix/nightmare | 3 | 0.333 | 0.333 | 0.333 | 0.333 | 0.333 | 0.000 | 0.000 | 0.333 | 0.333 | 0.333 | 0.333 | 0.333 | 0.333 |
| full_mix/normal | 2 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| full_mix/prog | 5 | 0.400 | 0.400 | 0.400 | 0.400 | 0.400 | 0.000 | 0.000 | 0.400 | 0.400 | 0.400 | 0.400 | 0.400 | 0.400 |
| isolated_drums/all | 10 | 0.600 | 0.600 | 0.600 | 0.500 | 0.500 | 1.000 | 0.000 | 0.567 | 0.556 | 0.600 | 0.600 | 0.600 | 0.550 |
| isolated_drums/nightmare | 3 | 0.333 | 0.333 | 0.333 | 0.333 | 0.333 | 1.000 | 0.000 | 0.333 | 0.333 | 0.333 | 0.333 | 0.333 | 0.333 |
| isolated_drums/normal | 2 | 0.500 | 0.500 | 0.500 | 0.000 | 0.000 | — | 0.000 | 0.333 | 0.000 | 0.500 | 0.500 | 0.500 | 0.250 |
| isolated_drums/prog | 5 | 0.800 | 0.800 | 0.800 | 0.800 | 0.800 | 1.000 | 0.000 | 0.800 | 0.800 | 0.800 | 0.800 | 0.800 | 0.800 |

## Items

| item | parse_ok | tempo_acc1 | tempo_acc2 | meter_time_acc | meter_seq_exact | meter_change_f1 | meter_false_change | downbeat_f1 | grouping_exact | hits_macro_f1 | hits_micro_f1 | hits_strict4_micro_f1 | v0_score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| p01_44_basic/isolated_drums | False | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 |
| p01_44_basic/full_mix | False | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 |
| p02_68/isolated_drums | True | 1.000 | 1.000 | 0.000 | 0.000 | — | 0.000 | 0.667 | 0.000 | 1.000 | 1.000 | 1.000 | 0.500 |
| p02_68/full_mix | False | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| p03_58/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p03_58/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p04_78_322/isolated_drums | False | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| p04_78_322/full_mix | False | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| p05_78_223/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p05_78_223/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p06_alt_78_44/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p06_alt_78_44/full_mix | False | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| p07_98/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p07_98/full_mix | False | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| p08_118/isolated_drums | False | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| p08_118/full_mix | False | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| p09_1516/isolated_drums | False | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| p09_1516/full_mix | True | 1.000 | 1.000 | 1.000 | 1.000 | — | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p10_prog_changes/isolated_drums | True | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| p10_prog_changes/full_mix | False | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | — | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
