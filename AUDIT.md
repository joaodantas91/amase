**AUDIT.md**

| Severity | Description |
|----------|-------------|
| **[MEDIUM]** | **Potential Path‑Traversal / Unvalidated Repository Path** – The new `amase reorder` command forwards a user‑supplied argument (`$1`) as `--repo` to `scripts/archive_backlog.py`. If `archive_backlog.py` uses this path to read or write files without canonicalisation, an attacker could supply a relative path such as `../../../../etc/passwd` and cause the script to operate outside the intended repository directory. Add real‑path validation (e.g., `os.path.realpath` and compare against an allowed root) inside the Python script or before invoking it. |
| **[LOW]** | **Missing Input Validation / Sanitisation for `--repo` Argument** – The Bash wrapper does not check that the supplied repository argument is a valid directory, nor does it reject suspicious characters (e.g., null bytes, shell metacharacters). Even though the argument is quoted when passed to Python, downstream code may treat it as a file system path. Perform a `[[ -d "$1" ]]` check and reject or normalise invalid inputs. |
| **[LOW]** | **Absence of Error Handling for the Exec Call** – `exec "$SCRIPT_DIR/scripts/archive_backlog.py" …` replaces the current shell process. If the Python script exits with a non‑zero status or raises an exception, the user receives no friendly error message and the original `amase` command line terminates abruptly. Consider invoking the script without `exec` and handling `$?` to surface a clear error. |
| **[LOW]** | **Test Coverage Gap** – `tests/test_amase_reorder.py` is added but contains no test cases. Without assertions, regressions (e.g., missing validation, path‑traversal fixes) can go unnoticed. Implement unit tests that verify: (1) proper handling of valid repo paths, (2) rejection of malicious paths, and (3) graceful error reporting. |
| **[INFO]** | **No Secrets or Credential Exposure** – The diff does not
ror reporting. |
| **[INFO]** | **No Secrets or Credential Exposure** – The diff does not |
```
---
