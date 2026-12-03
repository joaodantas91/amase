**AUDIT.md**

```
[HIGH] Deletion of historical audit record  
- The `AUDIT.md` file was completely cleared in this commit, erasing prior audit summaries and the documented removal of the post‑merge Sentinel audit gate. This eliminates traceability of past security checks and disables the automatic verification step that ensures every merge complies with security invariants, increasing the risk of undetected malicious or non‑compliant changes reaching the main branch.

[HIGH] Hard‑coded master API key in `scripts/fleet.py`  
- `API_KEY = os.getenv("LITELLM_API_KEY", "sk-amase-master-key")` embeds a master‑level secret directly in source control. Even as a placeholder, it encourages committing real keys and provides an attacker with a valid credential if the default is ever used in production.

[MEDIUM] Unvalidated configurable endpoint URLs (`GITHUB_MODELS_URL`, `GROQ_API_URL`)  
- These URLs are sourced from environment variables and default to public endpoints. No validation (e.g., scheme, hostname whitelist) is performed before they are used in HTTP requests. An attacker who can influence the environment could point the service to a malicious server (SSRF) or intercept traffic.

[LOW] Missing input validation / sanitization for `prompt` and `system_prompt`  
- The `query_github_models` and `query_fleet` functions forward raw `prompt` and `system_prompt` strings directly to external LLM APIs. While the downstream API may
