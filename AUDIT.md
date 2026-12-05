Core invariants verified clean.

- [INFO] `scripts/diagnose-failure.py`: Added `--skip-model-abort` flag parsing and early-exit guard when `signature == "MODEL_ABORT"`. No injection, permission, duplication, or validation issues observed.
- [INFO] `scripts/dispatch-worker.sh`: Passed `--skip-model-abort` to `diagnose-failure.py` invocations with properly quoted arguments. No issues observed.
t` to `diagnose-failure.py` invocations with properly quoted arguments. No issues observed. |
```
---
