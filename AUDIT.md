**AUDIT.md**

| Severity | Description |
|----------|-------------|
| **[MEDIUM]** | **Unvalidated `--remove` task‑ID argument** – The CLI (outside this diff) still forwards the raw `TASK_ID` supplied to `scripts/pm.py` without any format check. If downstream code interpolates this value into a shell command, SQL query, or template, an attacker could achieve command/SQL/template injection. Add strict validation (e.g., numeric ID or whitelist regex) before using the argument. |
| **[LOW]** | **Potential command injection via `Criteria` field** – `validate_task_block` only checks for truncated strings (`...`, `…`, `\`, `&&`, `||`, `|`). It does **not** reject or escape other dangerous shell metacharacters (e.g., `;`, `` ` ``, `$()`, `>`, `<`). If the generated “Criteria” is later executed by a subprocess, an attacker could inject arbitrary commands. Extend validation to either whitelist safe patterns or safely pass the criteria to a subprocess (e.g., via `subprocess.run(..., shell=False)`). |
| **[LOW]** | **Path‑traversal risk in `Files` entries** – The new file‑count guard limits the number of files but does **not** verify that each file path is confined to the allowed repository root. A malicious user could specify `../../../../etc/passwd` and cause downstream file‑system operations to escape the project sandbox. Add canonicalisation (`realpath`) and root‑prefix checks for every file listed. |
| **[INFO]** | **No hard‑coded secrets, tokens, or credential exposure** – The diff does not introduce any literal secrets. |
| **[INFO]** | **No duplicate helper utilities detected** – The added validation logic is new and does not duplicate existing helpers in shared modules. |
| **[INFO]** | **Test coverage gap** – Existing unit tests do not cover the new `Files`‑count validation nor the tightened prompt wording. Add tests for (1) rejecting >2 files, (2) rejecting unsafe `Criteria` strings, and (3) proper handling of malformed `--remove` IDs. |

**Remediation Summary**

1. **CLI argument validation** – Implement a whitelist regex (e.g., `^TASK-\d{2}$`) for the `--remove` flag before passing to `pm.py`.  
2. **Secure Criteria handling** – Either (a) enforce a strict whitelist of allowed characters/patterns, or (b) execute criteria via a non‑shell subprocess with arguments
ed characters/patterns, or (b) execute criteria via a non‑shell subprocess with arguments |
```
---
