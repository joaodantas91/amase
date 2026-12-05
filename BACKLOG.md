# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-138: Optimize generate-agent prefix cache and DSL boundaries**
  - **Goal:** Move static scope and persona directives before dynamic Timestamp/Target Project/AST/Task sections in `scripts/generate-agent.sh`, deduplicate repeated BUILDER BOUNDARIES rules into a compact DSL preserving NEVER/ONLY/paths, and scope adaptive guardrails to local repo `retrospectives.jsonl` with unit tests.
  - **Files:** `scripts/generate-agent.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py`

- [ ] **TASK-139: Gate ui-ux-pro-max skill and deduplicate worktree skills**
  - **Goal:** Update `scripts/run-task.sh` so `ui-ux-pro-max` is only copied into worktrees on UI tasks and avoid duplicating both `skills/` and `.agents/skills/`, with unit tests in `tests/test_run_task.py`.
  - **Files:** `scripts/run-task.sh`, `tests/test_run_task.py`
  - **Criteria:** `python3 -m unittest tests/test_run_task.py`

- [ ] **TASK-140: Sync amase-invariants and trim skill boilerplate**
  - **Goal:** Reconcile `skills/amase-invariants/SKILL.md` and `.agents/skills/amase-invariants/SKILL.md` so both share identical, compact rules with all NEVER/paths invariants intact.
  - **Files:** `skills/amase-invariants/SKILL.md`, `.agents/skills/amase-invariants/SKILL.md`
  - **Criteria:** `python3 -m unittest discover -s tests`

- [ ] **TASK-141: Trim verbose examples from caveman and ponytail skills**
  - **Goal:** Remove verbose example blocks from `skills/caveman/SKILL.md` and `skills/ponytail/SKILL.md` while preserving all core rules, NEVER constraints, and path references.
  - **Files:** `skills/caveman/SKILL.md`, `skills/ponytail/SKILL.md`
  - **Criteria:** `python3 -m unittest discover -s tests`

- [ ] **TASK-142: Compact pm and scout payloads with TOON/TSV lists**
  - **Goal:** Update `scripts/pm.py` to use a 1-line status and compact TOON/TSV lists for files and titles, with unit tests in `tests/test_pm.py`.
  - **Files:** `scripts/pm.py`, `tests/test_pm.py`
  - **Criteria:** `python3 -m unittest tests/test_pm.py`

- [ ] **TASK-143: Compact scout payload and strip deferred discovery items**
  - **Goal:** Update `scripts/scout.py` to use compact TOON/TSV lists for commits and gaps and strip `[DEFERRED]` entries before slicing `.amase/discovery.md`, verified by `tests/test_pm.py`.
  - **Files:** `scripts/scout.py`, `tests/test_pm.py`
  - **Criteria:** `python3 -m unittest tests/test_pm.py`

- [ ] **TASK-144: Enforce reviewer cap and preserve nocompress tags**
  - **Goal:** Update `scripts/reviewer.py` to cap findings at `<=8` with compact output and add unit tests in `tests/test_reviewer.py`.
  - **Files:** `scripts/reviewer.py`, `tests/test_reviewer.py`
  - **Criteria:** `python3 -m unittest tests/test_reviewer.py`

- [ ] **TASK-145: Preserve nocompress blocks in prune-prompt.py**
  - **Goal:** Update `scripts/prune-prompt.py` to preserve `<!-- nocompress -->` blocks intact during prompt pruning and verify with `tests/test_reviewer.py`.
  - **Files:** `scripts/prune-prompt.py`, `tests/test_reviewer.py`
  - **Criteria:** `python3 -m unittest tests/test_reviewer.py`
