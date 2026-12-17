	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-182: Align token_audit Pruning With prune-prompt nocompress Preservation**
  - **Goal:** Make `scripts/token_audit.py` reuse or match `scripts/prune-prompt.py` behavior so `<!-- nocompress -->` blocks are preserved during savings estimates instead of being falsely counted as pruned savings (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/token_audit.py:31`, `scripts/prune-prompt.py:5`, `scripts/prune-prompt.py:29`)
  - **Files:** scripts/token_audit.py, tests/test_token_audit.py
  - **Criteria:** `python3 -m unittest tests.test_token_audit && python3 scripts/token_audit.py --strict && .amase/test-gate.sh` exits 0, with a test asserting a `<!-- nocompress -->...<!-- /nocompress -->` block is preserved unchanged and contributes zero pruning savings

- [ ] **TASK-183: Enforce Prompt 3KB Token Budget in Self-Test Gate**
  - **Goal:** Run `scripts/token_audit.py --strict` from `.amase/test-gate.sh` so persona and prompt files exceeding the 3KB scope boundary fail the gate deterministically (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `.amase/test-gate.sh:35`, `scripts/token_audit.py:226`, `.amase/scope.md` "Prompt Specifications ... must stay under 3KB per file")
  - **Files:** .amase/test-gate.sh, tests/test_prompt_budget_gate.py
  - **Criteria:** `python3 -m unittest tests.test_prompt_budget_gate && .amase/test-gate.sh` exits 0, with a test proving the gate invokes `token_audit.py --strict` and exits non-zero when a prompt file exceeds `--max-bytes`
