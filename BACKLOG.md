# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-01: Add API key placeholders to .env.example**
  - **Goal:** Insert empty placeholder entries for `KILO_API_KEY`, `MISTRAL_API_KEY`, `OPENCODE_ZEN_API_KEY`, and `LLM7_API_KEY` into the project's `.env.example` file.
  - **Files:** `.env.example`
  - **Criteria:** `grep -q "^KILO_API_KEY=" .env.example && grep -q "^MISTRAL_API_KEY=" .env.example && grep -q "^OPENCODE_ZEN_API_KEY=" .env.example && grep -q "^LLM7_API_KEY=" .env.example && ./.amase/test-gate.sh`
