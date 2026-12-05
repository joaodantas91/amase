**AUDIT.md**

| Severity | Description |
|----------|-------------|
| **[MEDIUM]** | **Missing validation for `--remove` TASK_ID argument** – The new `--remove` flag accepts any string as `TASK_ID` and forwards it directly to `scripts/pm.py` via `python3 "$SCRIPT_DIR/scripts/pm.py" "${PM_ARGS[@]}"`. If `pm.py` later interpolates this value into a shell command, SQL query, or template without proper sanitisation, an attacker could achieve command/SQL/template injection. Add format validation (e.g., enforce numeric IDs or a strict regex) before appending to `PM_ARGS`. |
| **[LOW]** | **Potential path‑traversal via `--repo` remains unchecked** – The script still forwards the user‑supplied repository path (`--repo "$TARGET_DIR"`) to downstream Python helpers without canonicalising or verifying that it resides under an allowed root. If any downstream code reads/writes files based on this path, a crafted value like `../../../../etc/passwd` could escape the intended directory. Consider using `realpath` and comparing against a whitelist root before passing the argument. |
| **[LOW]** | **Lack of error handling for the `pm.py` invocation** – The script invokes `python3 "$SCRIPT_DIR/scripts/pm.py"` and exits immediately on success. If `pm.py` exits with a non‑zero status, the user receives no diagnostic output. Capture `$?` and emit a friendly error message before exiting. |
| **[INFO]** | **No hard‑coded secrets, tokens, or credential exposure** – The diff does not introduce any secret literals or credential handling. |
| **[INFO]** | **No duplicate helper utilities detected** – The added `--remove` handling is a thin wrapper around existing `pm.py` functionality; no new utility functions are reinvented. |
| **[INFO]** | **Test coverage gap** – `tests/test_cli_wiring.py` is expanded but the new `--remove` path is not exercised. Adding unit tests that (1) pass a valid task ID, (2) pass a
-remove` path is not exercised. Adding unit tests that (1) pass a valid task ID, (2) pass a |
```
---
