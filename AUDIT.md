**AUDIT.md**

| Severity | Description |
|----------|-------------|
| **[MEDIUM]** | **Unvalidated CLI arguments** – The newly added flags `--failure-output`, `--retry-count`, and `--split-threshold` are accepted verbatim (`"$2"` is stored directly) with **no format or type validation**. If these values are later interpolated into shell commands, file paths, or numeric contexts, they could enable command injection, uncontrolled resource consumption, or logic errors. Implement strict validation (e.g., numeric regex for counts, whitelist of allowed file‑path patterns for `--failure-output`). |
| **[LOW]** | **Path‑traversal risk via `--failure-output`** – The argument is intended to specify where failure logs are written, but the script does not canonicalise or restrict the path. An attacker could supply `../../../../etc/passwd` (or similar) and cause the script to write outside the intended repository sandbox. Apply `realpath` and ensure the target resides under `$TARGET_REPO/.amase/failures`. |
| **[LOW]** | **Missing numeric bounds for `--retry-count` / `--split-threshold`** – Without upper‑limit checks, a malicious caller could request an extremely large retry count or split threshold, leading to denial‑of‑service (excessive loops, resource exhaustion). Enforce reasonable caps (e.g., `0 < RETRY_COUNT ≤ 10`). |
| **[INFO]** | **No hard‑coded secrets, tokens, or credential exposure** – The diff does not introduce any literal secrets. |
| **[INFO]** | **No prototype pollution or unsafe object manipulation** – The changes are confined to a Bash script; prototype pollution is not applicable. |
| **[INFO]** | **No permission escalation or broadened scope** – The script continues to run with the same user privileges; no new file‑system or network permissions are requested. |
| **[INFO]** |
ser privileges; no new file‑system or network permissions are requested. |
| **[INFO]** | |
```
---
