Core invariants verified clean.

- [INFO] `AUDIT.md`: Cleared stale/accidental LLM reasoning output.
- [INFO] `scripts/quota_manager.py`: Added negative-caching helpers (`invalid_model_key`, `is_invalid_model_error`, `_remaining_minutes`) and updated `check_quota` to check invalid-model entries before provider cooldowns. No injection, permission, duplication, or validation issues observed in the diff.
ooldowns. No injection, permission, duplication, or validation issues observed in the diff. |
```
---
