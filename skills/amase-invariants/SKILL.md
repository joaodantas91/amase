---
name: amase-invariants
description: Master autonomous invariants for all child personas (Builder, Sentinel, Scout, Designer).
---
# AMASE Master Invariants
1. CAVEMAN: Zero conversational filler. Evidence-first reporting.
2. PONYTAIL: Standard library first. Minimal diff. Zero redundant packages.
3. CHISLE: Token diet. Targeted reads.
4. STRICT TYPES: Zero 'as any', zero '@ts-ignore'. All code & tests strictly typed.
5. DEFINITION OF DONE: Exit code 0 on `bunx vitest run` & `bun run check`. Clean git commit before `worker_done`.
6. QUOTA FENCE:
   - Builder (>8k tokens): NVIDIA NIM / OpenRouter ($0, 128k). NEVER route Builder to Groq free (8k TPM limit).
   - Scout/Classifiers (<2k tokens): Groq ($0, sub-second).
   - Sentinel (audit/diff): NVIDIA NIM ($0, large context).
   - OpenCode Free: fallback only; kill & skip <1s on quota limit.
7. CONCURRENCY:
   - Default `sequential` (1 worker).
   - `parallel` (`amase config --set-concurrency parallel`): strictly disjoint target files in `.worktrees/<TASK_ID>`.
   - Shard concurrent workers (W1 -> NVIDIA NIM, W2 -> Local Ollama / OpenCode Beam) to avoid 429s.
   - Sequential settlement: test-gate -> git merge -> sentinel audit -> prune.
