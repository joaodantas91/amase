**AUDIT.md**

```
[MEDIUM] Removal of post‑merge Sentinel audit gate
- The `amase` script previously invoked `scripts/sentinel.py` after a task completed to run an automated security audit on the merged commit. This call has been removed.
- Impact: Automatic verification of merged code against security invariants is no longer performed, increasing the risk that malicious or non‑compliant changes reach the repository without detection.
- Recommendation: Re‑introduce the Sentinel audit step or ensure an equivalent CI job runs the audit on every merge/push.

[LOW] Deletion of historical audit record
- The previous `AUDIT.md` content, which documented the last successful audit (`Core invariants verified clean`), has been cleared.
- Impact: Loss of traceability makes it harder to verify when the last clean audit occurred and may impede compliance audits.
- Recommendation: Restore a summary line (e.g., `Core invariants verified clean`) after each audit run to maintain an auditable trail.

[INFO] No new executable code introduced
- The changes to `dispatch-worker.sh` only reorder an array entry; no new commands, external inputs, or file paths are introduced.
- No injection vectors, prototype pollution, permission escalations, or secret exposures were added.

[INFO] No code duplication detected
- No new helper functions or utilities were added; existing code was merely reordered.

[INFO] Input validation and error handling unchanged
- No new user‑controlled inputs were introduced; existing validation remains intact.

Core invariants verified clean (aside from the noted regressions above).
