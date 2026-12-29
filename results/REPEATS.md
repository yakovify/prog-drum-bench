# Repeated runs (mean ± sd across runs; grader `progdrumbench.grader.v0.3`)

meter_change_f1 = change passages only (p06, p10); meter_false_change = steady passages, lower is better; hits_macro_f1 = mean of kick/snare/cymbal F1.

| config | runs | condition | parse_ok_rate | tempo_acc1 | tempo_acc2 | meter_time_acc | meter_change_f1 | meter_false_change | grouping_exact | downbeat_f1 | hits_macro_f1 | v0_score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| onset | 1 | iso | 1.00 | 0.70 | 1.00 | 0.15 | 0.00 | 0.00 | 0.00 | 0.08 | 0.66 | 0.38 |
| onset | 1 | full | 1.00 | 0.70 | 0.90 | 0.16 | 0.00 | 0.00 | 0.00 | 0.06 | 0.67 | 0.39 |
| google/gemini-4-carbon [effort=minimal] | 1 | iso | 1.00 | 0.30 | 0.30 | 0.22 | 0.09 | 0.00 | 0.11 | 0.31 | 0.32 | 0.26 |
| google/gemini-4-carbon [effort=minimal] | 1 | full | 1.00 | 0.20 | 0.20 | 0.41 | 0.00 | 0.25 | 0.33 | 0.33 | 0.27 | 0.30 |
| google/gemini-4-carbon [effort=low] | 3 | iso | 1.00 ± 0.00 | 0.33 ± 0.12 | 0.47 ± 0.06 | 0.13 ± 0.01 | 0.06 ± 0.05 | 0.04 ± 0.07 | 0.08 ± 0.12 | 0.16 ± 0.00 | 0.25 ± 0.02 | 0.20 ± 0.06 |
| google/gemini-4-carbon [effort=low] | 3 | full | 1.00 ± 0.00 | 0.23 ± 0.06 | 0.47 ± 0.12 | 0.32 ± 0.09 | 0.03 ± 0.05 | 0.04 ± 0.07 | 0.23 ± 0.01 | 0.29 ± 0.01 | 0.34 ± 0.04 | 0.29 ± 0.04 |
| google/gemini-4-argon | 3 | iso | 1.00 ± 0.00 | 0.17 ± 0.06 | 0.30 ± 0.10 | 0.23 ± 0.17 | 0.00 ± 0.00 | 0.04 ± 0.07 | 0.19 ± 0.13 | 0.22 ± 0.07 | 0.28 ± 0.04 | 0.20 ± 0.07 |
| google/gemini-4-argon | 3 | full | 1.00 ± 0.00 | 0.13 ± 0.06 | 0.30 ± 0.00 | 0.30 ± 0.03 | 0.11 ± 0.05 | 0.00 ± 0.00 | 0.20 ± 0.08 | 0.20 ± 0.02 | 0.27 ± 0.02 | 0.23 ± 0.01 |
| google/gemini-helium [effort=minimal] | 1 | iso | 1.00 | 0.10 | 0.20 | 0.18 | 0.00 | 0.00 | 0.00 | 0.26 | 0.29 | 0.15 |
| google/gemini-helium [effort=minimal] | 1 | full | 1.00 | 0.30 | 0.50 | 0.18 | 0.00 | 0.00 | 0.00 | 0.33 | 0.33 | 0.22 |
| google/gemini-4-neon [effort=low] | 3 | iso | 1.00 ± 0.00 | 0.07 ± 0.06 | 0.17 ± 0.06 | 0.16 ± 0.03 | 0.00 ± 0.00 | 0.04 ± 0.07 | 0.04 ± 0.06 | 0.24 ± 0.04 | 0.33 ± 0.03 | 0.15 ± 0.02 |
| google/gemini-4-neon [effort=low] | 3 | full | 1.00 ± 0.00 | 0.13 ± 0.06 | 0.23 ± 0.06 | 0.21 ± 0.07 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.05 ± 0.06 | 0.41 ± 0.13 | 0.34 ± 0.05 | 0.19 ± 0.03 |
| constant | 1 | iso | 1.00 | 0.20 | 0.20 | 0.18 | 0.00 | 0.00 | 0.00 | 0.25 | 0.33 | 0.19 |
| constant | 1 | full | 1.00 | 0.20 | 0.20 | 0.18 | 0.00 | 0.00 | 0.00 | 0.25 | 0.33 | 0.19 |
| google/gemini-4-hydrogen [effort=low] | 3 | iso | 1.00 ± 0.00 | 0.17 ± 0.06 | 0.17 ± 0.06 | 0.18 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.24 ± 0.02 | 0.32 ± 0.02 | 0.18 ± 0.02 |
| google/gemini-4-hydrogen [effort=low] | 3 | full | 1.00 ± 0.00 | 0.17 ± 0.06 | 0.20 ± 0.10 | 0.21 ± 0.06 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.04 ± 0.06 | 0.23 ± 0.06 | 0.31 ± 0.04 | 0.19 ± 0.05 |
| google/gemini-2.5-pro [think=1024] | 3 | iso | 1.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.28 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.25 ± 0.00 | 0.17 ± 0.01 | 0.22 ± 0.01 | 0.18 ± 0.00 |
| google/gemini-2.5-pro [think=1024] | 3 | full | 1.00 ± 0.00 | 0.03 ± 0.06 | 0.07 ± 0.06 | 0.31 ± 0.06 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.21 ± 0.06 | 0.14 ± 0.02 | 0.24 ± 0.01 | 0.18 ± 0.03 |
| google/gemini-helium [effort=medium] | 1 | iso | 1.00 | 0.10 | 0.20 | 0.18 | 0.00 | 0.00 | 0.00 | 0.29 | 0.32 | 0.17 |
| google/gemini-helium [effort=medium] | 1 | full | 1.00 | 0.10 | 0.20 | 0.15 | 0.00 | 0.00 | 0.00 | 0.39 | 0.36 | 0.17 |
| google/gemini-helium [effort=high] | 1 | iso | 0.80 | 0.10 | 0.20 | 0.10 | 0.00 | 0.00 | 0.00 | 0.33 | 0.33 | 0.16 |
| google/gemini-helium [effort=high] | 1 | full | 0.90 | 0.10 | 0.20 | 0.15 | 0.00 | 0.00 | 0.00 | 0.37 | 0.32 | 0.16 |
| google/gemini-helium [effort=low] | 3 | iso | 1.00 ± 0.00 | 0.20 ± 0.00 | 0.23 ± 0.06 | 0.18 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.30 ± 0.01 | 0.32 ± 0.02 | 0.19 ± 0.01 |
| google/gemini-helium [effort=low] | 3 | full | 1.00 ± 0.00 | 0.10 ± 0.00 | 0.17 ± 0.06 | 0.18 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.30 ± 0.01 | 0.30 ± 0.02 | 0.16 ± 0.01 |
| hihat_spam | 1 | iso | 1.00 | 0.20 | 0.20 | 0.18 | 0.00 | 0.00 | 0.00 | 0.25 | 0.19 | 0.15 |
| hihat_spam | 1 | full | 1.00 | 0.20 | 0.20 | 0.18 | 0.00 | 0.00 | 0.00 | 0.25 | 0.19 | 0.15 |
| openai/gpt-6.3-astra | 3 | iso | 1.00 ± 0.00 | 0.03 ± 0.06 | 0.13 ± 0.15 | 0.25 ± 0.10 | 0.03 ± 0.05 | 0.42 ± 0.19 | 0.22 ± 0.08 | 0.26 ± 0.09 | 0.29 ± 0.03 | 0.19 ± 0.02 |
| openai/gpt-6.3-astra | 3 | full | 1.00 ± 0.00 | 0.10 ± 0.17 | 0.20 ± 0.20 | 0.18 ± 0.07 | 0.11 ± 0.13 | 0.17 ± 0.07 | 0.07 ± 0.06 | 0.18 ± 0.02 | 0.23 ± 0.02 | 0.15 ± 0.08 |
| google/gemini-3.8-flash | 1 | iso | 0.90 | 0.00 | 0.10 | 0.18 | 0.00 | 0.00 | 0.00 | 0.14 | 0.21 | 0.10 |
| google/gemini-3.8-flash | 1 | full | 1.00 | 0.10 | 0.10 | 0.18 | 0.00 | 0.00 | 0.00 | 0.14 | 0.22 | 0.13 |
| openai/gpt-audio | 3 | iso | 1.00 ± 0.00 | 0.10 ± 0.00 | 0.10 ± 0.00 | 0.18 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.23 ± 0.01 | 0.07 ± 0.00 | 0.10 ± 0.00 |
| openai/gpt-audio | 3 | full | 1.00 ± 0.00 | 0.20 ± 0.00 | 0.20 ± 0.00 | 0.18 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.25 ± 0.00 | 0.08 ± 0.01 | 0.12 ± 0.00 |
| google/gemini-3.1-pro-preview [effort=low] | 2 | iso | 0.95 ± 0.07 | 0.10 ± 0.00 | 0.10 ± 0.00 | 0.23 ± 0.07 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.14 ± 0.01 | 0.23 ± 0.00 | 0.14 ± 0.02 |
| google/gemini-3.1-pro-preview [effort=low] | 2 | full | 0.95 ± 0.07 | 0.05 ± 0.07 | 0.05 ± 0.07 | 0.13 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.20 ± 0.05 | 0.18 ± 0.03 | 0.10 ± 0.04 |
| google/gemini-3.8-flash [effort=low] | 3 | iso | 1.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.18 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.17 ± 0.01 | 0.18 ± 0.01 | 0.09 ± 0.00 |
| google/gemini-3.8-flash [effort=low] | 3 | full | 1.00 ± 0.00 | 0.00 ± 0.00 | 0.17 ± 0.06 | 0.18 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.19 ± 0.02 | 0.21 ± 0.02 | 0.10 ± 0.00 |
| gemma4:e4b | 1 | iso | 1.00 | 0.00 | 0.00 | 0.28 | 0.00 | 0.00 | 0.11 | 0.14 | 0.12 | 0.13 |
| gemma4:e4b | 1 | full | 1.00 | 0.00 | 0.00 | 0.18 | 0.00 | 0.00 | 0.14 | 0.17 | 0.10 | 0.09 |

## Agent-harness track (isolated DSP / tool-assisted)

Isolated coding-agent runs scored via `--model file` (separate track from one-shot native audio perception).

| config | runs | condition | parse_ok_rate | tempo_acc1 | tempo_acc2 | meter_time_acc | meter_change_f1 | meter_false_change | grouping_exact | downbeat_f1 | hits_macro_f1 | v0_score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| harness_claude_claude-opus-5-6_pure_dsp | 2 | iso | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 0.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 |
| harness_claude_claude-opus-5-6_pure_dsp | 2 | full | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 0.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 | 1.00 ± 0.00 |
| harness_antigravity_gemini-4-neon-medium_pure_dsp | 1 | iso | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| harness_antigravity_gemini-4-neon-medium_pure_dsp | 1 | full | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| harness_codex_gpt-6-astra_pure_dsp | 1 | iso | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.99 | 1.00 |
| harness_codex_gpt-6-astra_pure_dsp | 1 | full | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.99 | 1.00 |
| harness_antigravity_gemini-4-neon-high_audio_plus_dsp | 1 | iso | 0.60 | 0.60 | 0.60 | 0.50 | 1.00 | 0.00 | 0.56 | 0.57 | 0.60 | 0.55 |
| harness_antigravity_gemini-4-neon-high_audio_plus_dsp | 1 | full | 0.30 | 0.30 | 0.30 | 0.30 | 0.00 | 0.00 | 0.33 | 0.30 | 0.30 | 0.30 |
