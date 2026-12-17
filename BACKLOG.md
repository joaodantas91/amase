	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-181: Block Forbidden Files and Type Bypasses in Worker Worktree Pre-Commit Hook**
  - **Goal:** Install a `.git/hooks/pre-commit` in each worker worktree that rejects staged files matching the Red Zone (`as any`, `@ts-ignore`, `.env*`) before the worker burns tokens in a retry loop (`Priority`: `P1`, `Confidence`: `MEDIUM`, `Evidence`: `.amase/discovery.md` "Pre-Commit Sandboxing Hook"; worktree setup in `scripts/dispatch-worker.sh:462`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_precommit_hook.py
  - **Criteria:** `python3 -m unittest tests.test_precommit_hook && .amase/test-gate.sh` exits 0, with tests proving the hook exits non-zero when a staged file contains `@ts-ignore` or a forbidden `.env` path and exits 0 for a clean staged file

- [ ] **TASK-ENG-01: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-01': All worker fleet models failed without producing a valid git commit for TASK-01
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** python3 -m py_compile scripts/dispatch-worker.sh 2>/dev/null || bash -n scripts/dispatch-worker.sh; .amase/test-gate.sh passes.
- [ ] **TASK-182: Align token_audit Pruning With prune-prompt nocompress Preservation**
  - **Goal:** Make `scripts/token_audit.py` reuse or match `scripts/prune-prompt.py` behavior so `<!-- nocompress -->` blocks are preserved during savings estimates instead of being falsely counted as pruned savings (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/token_audit.py:31`, `scripts/prune-prompt.py:5`, `scripts/prune-prompt.py:29`)
  - **Files:** scripts/token_audit.py, tests/test_token_audit.py
  - **Criteria:** `python3 -m unittest tests.test_token_audit && python3 scripts/token_audit.py --strict && .amase/test-gate.sh` exits 0, with a test asserting a `<!-- nocompress -->...<!-- /nocompress -->` block is preserved unchanged and contributes zero pruning savings
- [ ] **TASK-183: Enforce Prompt 3KB Token Budget in Self-Test Gate**
  - **Goal:** Run `scripts/token_audit.py --strict` from `.amase/test-gate.sh` so persona and prompt files exceeding the 3KB scope boundary fail the gate deterministically (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `.amase/test-gate.sh:35`, `scripts/token_audit.py:226`, `.amase/scope.md` "Prompt Specifications ... must stay under 3KB per file")
  - **Files:** .amase/test-gate.sh, tests/test_prompt_budget_gate.py
  - **Criteria:** `python3 -m unittest tests.test_prompt_budget_gate && .amase/test-gate.sh` exits 0, with a test proving the gate invokes `token_audit.py --strict` and exits non-zero when a prompt file exceeds `--max-bytes`
