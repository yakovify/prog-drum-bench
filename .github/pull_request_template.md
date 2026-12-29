## What and why

<!-- What this changes and the reason. Link the issue if there is one. -->

## Testing

- [ ] `.venv/bin/python -m pytest` passes

## If this adds model runs

<!-- Delete this section if it does not apply. Steps: CONTRIBUTING.md, "Submit a model run". -->

- Model and flags used (reasoning effort, max tokens, temperature):
- [ ] Each run is complete: `n_items_completed` is 20, `stopped` is null, and there are no `error.txt` files
- [ ] The run folders are unedited and in their own commit
- [ ] The tables, charts and viewer are rebuilt in a second commit
- [ ] No API keys are in the diff

## If this changes the prompt, dataset or graders

<!-- Delete this section if it does not apply. Rules: AGENTS.md, "Do not break these". -->

- [ ] It adds a new version and does not edit an existing one
- How existing scores move:
