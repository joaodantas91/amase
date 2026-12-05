#!/usr/bin/env python3
"""
AMASE Free Fleet Invocation Helper
Executes prompts against the $0 Free Model Fleet.
Headless, fast, zero GUI tab popups.
1. Checks local LiteLLM Proxy (:4000) if active.
2. Gracefully falls back to headless OpenCode CLI (nemotron-3.5-lightning-free, etc.).
3. Falls back to Local Ollama daemon (localhost:11434) for 100% offline, unlimited tokens.
4. Falls back to GitHub Models (models.github.ai) using GITHUB_TOKEN or gh CLI.
5. Falls back to direct Groq API if key is present.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

OPENCODE_BIN = os.getenv("OPENCODE_BIN", "/home/joao/.bun/bin/opencode")
LITELLM_URL = os.getenv("LITELLM_URL", "http://localhost:4000/v1/chat/completions")
API_KEY = os.getenv("LITELLM_API_KEY", "sk-amase-master-key")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
GITHUB_MODELS_URL = os.getenv("GITHUB_MODELS_URL", "https://models.github.ai/inference/chat/completions")
GROQ_API_URL = os.getenv("GROQ_API_URL", "https://api.groq.com/openai/v1/chat/completions")
KILO_API_URL = os.getenv("KILO_API_URL", "https://api.kilo.ai/api/gateway")
MISTRAL_API_URL = os.getenv("MISTRAL_API_URL", "https://api.mistral.ai/v1")
OPENCODE_ZEN_API_URL = os.getenv("OPENCODE_ZEN_API_URL", "https://opencode.ai/zen/v1")

CACHE_DIR = os.path.expanduser("~/.amase/cache")
CACHE_FILE = os.path.join(CACHE_DIR, "models.json")
CACHE_TTL_SECONDS = 900  # 15 minutes

LAST_USAGE = {"tokens_in": 0, "tokens_out": 0, "model": ""}


def get_last_usage():
    """Return token usage dictionary from the most recent fleet call."""
    return dict(LAST_USAGE)


def _load_cache(cache_file: str = CACHE_FILE, ttl: int = CACHE_TTL_SECONDS) -> dict | None:
    """Load cache from file if it exists and is not expired."""
    if not os.path.exists(cache_file):
        return None
    try:
        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        expires_at = data.get("expires_at", 0)
        if time.time() < expires_at:
            return data.get("models", [])
        return None
    except Exception:
        return None


def _save_cache(models: list, cache_file: str = CACHE_FILE) -> None:
    """Save model list to cache file with TTL timestamp."""
    os.makedirs(os.path.dirname(cache_file), exist_ok=True)
    temp_file = f"{cache_file}.tmp.{os.getpid()}"
    try:
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump({"models": models, "expires_at": time.time() + CACHE_TTL_SECONDS}, f, indent=2)
        os.replace(temp_file, cache_file)
    except Exception:
        if os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except OSError:
                pass


def get_models() -> list[str]:
    """
    Discover available free fleet models live, with cache.

    Scans agy and OpenCode model directories, caches discovered model IDs
    in a JSON file with a 15-minute TTL, and returns the model list.
    Returns the FREE_MODELS list by default, refreshed from live discovery
    when cache is stale or missing.
    """
    cached = _load_cache()
    if cached is not None:
        return cached

    # Live discovery: scan agy models if agy is available
    agy_models: list[str] = []
    try:
        agy_bin = os.getenv("AGY_BIN", "/home/joao/.local/bin/agy")
        if os.path.exists(agy_bin) and os.access(agy_bin, os.X_OK):
            res = subprocess.run(
                [agy_bin, "list", "--output-format", "json"],
                capture_output=True, text=True, timeout=15
            )
            if res.returncode == 0 and res.stdout.strip():
                agy_data = json.loads(res.stdout)
                if isinstance(agy_data, list):
                    agy_models = [m.get("model", m.get("name", "")) for m in agy_data if m.get("model") or m.get("name")]
                elif isinstance(agy_data, dict):
                    agy_models = [agy_data.get("model", agy_data.get("name", ""))]
    except Exception:
        agy_models = []

    # Include known free OpenCode models
    known_models = list(FREE_MODELS)

    # Combine and deduplicate
    all_models = list(dict.fromkeys(agy_models + known_models))
    _save_cache(all_models)
    return all_models


def _extract_usage_tokens(usage_obj) -> tuple[int, int]:
    """Extract (input_tokens, output_tokens) from a usage dictionary."""
    if not isinstance(usage_obj, dict):
        return 0, 0
    try:
        tin = int(usage_obj.get("input_tokens") or usage_obj.get("prompt_tokens") or 0)
    except (TypeError, ValueError):
        tin = 0
    try:
        tout = int(usage_obj.get("output_tokens") or usage_obj.get("completion_tokens") or 0)
    except (TypeError, ValueError):
        tout = 0
    return max(0, tin), max(0, tout)


def _extract_agy_text(obj) -> str:
    """Extract primary response text from an agy JSON event or result object."""
    if not isinstance(obj, dict):
        return ""
    for key in ("result", "response", "text", "content", "message"):
        val = obj.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
        if isinstance(val, dict):
            nested = _extract_agy_text(val)
            if nested:
                return nested
        if isinstance(val, list):
            parts = []
            for item in val:
                if isinstance(item, dict) and isinstance(item.get("text"), str):
                    parts.append(item["text"])
                elif isinstance(item, str):
                    parts.append(item)
            joined = " ".join(parts).strip()
            if joined:
                return joined
    for nested_key in ("agent_response", "step_update"):
        nested = obj.get(nested_key)
        if isinstance(nested, dict):
            text = _extract_agy_text(nested)
            if text:
                return text
    return ""


def parse_agy_json_output(raw_output: str) -> tuple[str, int, int]:
    """
    Parse agy `--output-format json` or `stream-json` NDJSON output.
    Returns (response_text, tokens_in, tokens_out). Falls back to plain text
    with (0, 0) when raw_output is not JSON.
    """
    stripped = (raw_output or "").strip()
    if not stripped:
        return "", 0, 0

    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        data = None

    if isinstance(data, dict):
        usage = data.get("usage")
        if not isinstance(usage, dict):
            for nested_key in ("result", "step_update"):
                nested = data.get(nested_key)
                if isinstance(nested, dict) and isinstance(nested.get("usage"), dict):
                    usage = nested["usage"]
                    break
        tin, tout = _extract_usage_tokens(usage)
        return _extract_agy_text(data), tin, tout

    parsed_any = False
    step_in = 0
    step_out = 0
    result_in = 0
    result_out = 0
    last_text = ""

    for line in stripped.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        parsed_any = True
        event = str(obj.get("event") or obj.get("type") or "").strip().lower()

        if event in ("result", "done", "complete", "finish"):
            inner = obj.get(event) if isinstance(obj.get(event), dict) else obj
            u = inner.get("usage") if isinstance(inner.get("usage"), dict) else obj.get("usage")
            rin, rout = _extract_usage_tokens(u)
            if rin > 0 or rout > 0:
                result_in, result_out = rin, rout
            text = _extract_agy_text(inner) or _extract_agy_text(obj)
            if text:
                last_text = text
        else:
            su = obj.get("step_update") if isinstance(obj.get("step_update"), dict) else obj
            u = su.get("usage") if isinstance(su.get("usage"), dict) else obj.get("usage")
            sin, sout = _extract_usage_tokens(u)
            step_in += sin
            step_out += sout
            text = _extract_agy_text(su) or _extract_agy_text(obj)
            if text:
                last_text = text

    if parsed_any:
        if result_in > 0 or result_out > 0:
            return last_text, result_in, result_out
        return last_text, step_in, step_out

    return stripped, 0, 0


FREE_MODELS = [
    "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "openrouter/openrouter/free",
    "opencode/nemotron-3.5-lightning-free",
    "opencode/beam-free",
    "opencode/deepseek-v4.1-flash-free",
    "opencode/flint-40b-free",
    "opencode/mimo-v2.6-flash-free",
]

# Upstream provider shards: distinct backends to prevent rate-limit (429) collisions during parallel execution
PROVIDER_SHARDS = [
    "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b",  # Shard 1: NVIDIA NIM
    "opencode/beam-free",                            # Shard 2: Beam / OpenCode
    "openrouter/openrouter/free",                    # Shard 3: OpenRouter Free
    "opencode/nemotron-3.5-lightning-free",          # Shard 4: Alternative OpenCode pool
    "opencode/deepseek-v4.1-flash-free",             # Shard 5: DeepSeek flash pool
    "kilo/auto-free",                                # Shard 6: Kilo Code Gateway
    "mistral/mistral-small-latest",                  # Shard 7: Mistral AI
    "opencode-zen/nemotron-3.5-lightning-free",      # Shard 8: OpenCode Zen HTTP
]


def get_sharded_model(worker_index: int, total_workers: int = 2) -> str:
    """
    Return a distinct upstream provider model for a worker in a concurrent batch,
    ensuring parallel workers do not trigger 429 rate limits against the same API key.
    """
    shards = list(PROVIDER_SHARDS)
    
    # If local Ollama coder is active, prioritize it as a zero-rate-limit shard
    ollama_models = get_local_ollama_models()
    coder_models = [m for m in ollama_models if "coder" in m.lower()]
    if coder_models:
        # Insert local Ollama coder into the shard rotation at index 1
        shards.insert(1, f"ollama/{coder_models[0]}")
    
    return shards[worker_index % len(shards)]



def get_local_ollama_models(host: str = OLLAMA_HOST):
    """Check if local Ollama daemon is reachable and return active model names."""
    try:
        req = urllib.request.Request(f"{host}/api/tags")
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            return models
    except Exception:
        return []


def query_ollama(prompt: str, system_prompt: str = "", model: str = None, host: str = OLLAMA_HOST, timeout: int = 45) -> str:
    """Query local Ollama daemon for offline, zero-cost, unlimited inference."""
    available = get_local_ollama_models(host)
    if not available:
        return ""

    selected_model = model
    if not selected_model or selected_model not in available:
        # Prefer coder models
        coder_models = [m for m in available if "coder" in m.lower()]
        selected_model = coder_models[0] if coder_models else available[0]

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": selected_model,
        "messages": messages,
        "stream": True,
        "options": {
            "temperature": 0.1,
            "num_predict": 1024,
        }
    }

    req = urllib.request.Request(
        f"{host}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )

    try:
        content_parts = []
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for line in resp:
                if line.strip():
                    chunk = json.loads(line.decode("utf-8"))
                    text = chunk.get("message", {}).get("content", "")
                    if text:
                        content_parts.append(text)
                    if chunk.get("done"):
                        LAST_USAGE["tokens_in"] = chunk.get("prompt_eval_count", 0)
                        LAST_USAGE["tokens_out"] = chunk.get("eval_count", 0)
                        LAST_USAGE["model"] = f"ollama/{selected_model}"
            return "".join(content_parts).strip()
    except Exception as e:
        sys.stderr.write(f"[-] Ollama query failed: {e}\n")
        return ""


def get_github_token() -> str:
    """Resolve GitHub token from environment, .env, or gh CLI."""
    token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if token and not token.startswith("your_"):
        return token

    # Check orchestrator .env
    env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path) as f:
                for line in f:
                    if line.startswith("GITHUB_TOKEN=") or line.startswith("GH_TOKEN="):
                        t = line.strip().split("=", 1)[1].strip('"\'')
                        if t and not t.startswith("your_"):
                            return t
        except Exception:
            pass

    # Check gh auth token
    try:
        gh_out = subprocess.check_output(["gh", "auth", "token"], stderr=subprocess.DEVNULL, text=True).strip()
        if gh_out and gh_out.startswith("gh"):
            return gh_out
    except Exception:
        pass

    return ""


def query_github_models(prompt: str, system_prompt: str = "", model: str = "openai/gpt-4o-mini", timeout: int = 15) -> str:
    """Direct query to GitHub Models inference service (models.github.ai)."""
    token = get_github_token()
    if not token:
        return ""

    url = GITHUB_MODELS_URL
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 1024,
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "AMASE/1.0"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            usage = data.get("usage", {})
            LAST_USAGE["tokens_in"] = usage.get("prompt_tokens", 0)
            LAST_USAGE["tokens_out"] = usage.get("completion_tokens", 0)
            LAST_USAGE["model"] = f"github/{model}"
            content = data["choices"][0]["message"].get("content") or ""
            return content.strip()
    except Exception as e:
        sys.stderr.write(f"[-] GitHub Models query failed: {e}\n")
        return ""


def query_fleet(prompt: str, system_prompt: str = "", model_hint: str = None, title: str = "", timeout: int = 60) -> str:
    """
    Query the free model pool with automatic failover across LiteLLM, OpenCode CLI,
    Local Ollama, GitHub Models, and direct Groq API.
    Runs headlessly in the background with zero tab popups.
    """
    # 0. Pro Tier via Antigravity CLI ('agy') when model_tier == 'pro' or model_hint starts with 'agy/'
    use_pro = os.getenv("AMASE_MODEL_TIER", "").lower() == "pro" or (model_hint and model_hint.startswith("agy/"))
    if not use_pro:
        cfg_path = os.path.join(os.getcwd(), ".amase", "config.json")
        if os.path.exists(cfg_path):
            try:
                u_req = urllib.request.Request("file://" + cfg_path)
                with urllib.request.urlopen(u_req, timeout=5) as cf:
                    if json.load(cf).get("model_tier") == "pro":
                        use_pro = True
            except Exception:
                pass
    if use_pro:
        agy_bin = os.getenv("AGY_BIN", "/home/joao/.local/bin/agy")
        if os.path.exists(agy_bin) and os.access(agy_bin, os.X_OK):
            pro_model = model_hint[4:] if (model_hint and model_hint.startswith("agy/")) else "gemini-3.8-flash-low"
            combined_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
            try:
                res = subprocess.run(
                    [
                        agy_bin,
                        "-p",
                        combined_prompt,
                        "--model",
                        pro_model,
                        "--mode",
                        "plan",
                        "--disable-slash-commands",
                        "--output-format",
                        "json",
                    ],
                    capture_output=True, text=True, timeout=min(timeout, 45)
                )
                if res.returncode == 0 and res.stdout.strip():
                    text, tokens_in, tokens_out = parse_agy_json_output(res.stdout)
                    if text:
                        LAST_USAGE["tokens_in"] = tokens_in
                        LAST_USAGE["tokens_out"] = tokens_out
                        LAST_USAGE["model"] = f"agy/{pro_model}"
                        return text
            except Exception as e:
                sys.stderr.write(f"[-] Agy Pro query failed: {e}\n")

    # 1. Try LiteLLM proxy if reachable
    try:
        model = model_hint or "scout-fleet"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt or "You are an autonomous AMASE agent."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.1,
            "max_tokens": 2048,
        }
        req = urllib.request.Request(
            LITELLM_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            }
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            usage = data.get("usage", {})
            LAST_USAGE["tokens_in"] = usage.get("prompt_tokens", 0)
            LAST_USAGE["tokens_out"] = usage.get("completion_tokens", 0)
            LAST_USAGE["model"] = model
            msg = data["choices"][0]["message"]
            content = msg.get("content") or msg.get("reasoning_content") or ""
            if content.strip():
                return content.strip()
    except Exception:
        pass  # Fall back to next options

    # 2. Direct Groq fallback if GROQ_API_KEY is present (blazing fast 1-2s response)
    groq_key = os.getenv("GROQ_API_KEY")
    if not groq_key:
        env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
        if os.path.exists(env_path):
            with open(env_path) as f:
                for line in f:
                    if line.startswith("GROQ_API_KEY="):
                        groq_key = line.strip().split("=", 1)[1].strip('"\'')
                        break
    if groq_key:
        try:
            url = GROQ_API_URL
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            payload = {
                "model": "openai/gpt-oss-120b",
                "messages": messages,
                "temperature": 0.1,
                "max_tokens": 1024,
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {groq_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "curl/8.0.0"
                }
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                usage = data.get("usage", {})
                LAST_USAGE["tokens_in"] = usage.get("prompt_tokens", 0)
                LAST_USAGE["tokens_out"] = usage.get("completion_tokens", 0)
                LAST_USAGE["model"] = "openai/gpt-oss-120b"
                content = data["choices"][0]["message"]["content"]
                if content.strip():
                    return content.strip()
        except Exception as e:
            sys.stderr.write(f"[-] Direct Groq fallback failed: {e}\n")

    # 3. GitHub Models auto-connector fallback (zero-config, 1-2s response)
    gh_content = query_github_models(prompt, system_prompt, model="openai/gpt-4o-mini", timeout=12)
    if gh_content.strip():
        return gh_content.strip()

    # 4. OpenCode CLI fallback (pure headless) with quota cache awareness
    if os.path.exists(OPENCODE_BIN) and os.access(OPENCODE_BIN, os.X_OK):
        combined_prompt = prompt
        if system_prompt:
            combined_prompt = f"{system_prompt}\n\n{prompt}"

        candidate_models = FREE_MODELS
        if model_hint and model_hint in FREE_MODELS:
            candidate_models = [model_hint] + [m for m in FREE_MODELS if m != model_hint]

        # Check quota manager if available
        try:
            import quota_manager
            candidate_models = [m for m in candidate_models if quota_manager.check_quota(m)[0]]
        except Exception:
            pass

        for m in candidate_models:
            try:
                cmd = [OPENCODE_BIN, "run", "--model", m, combined_prompt]
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=min(timeout, 30))
                if res.returncode == 0 and res.stdout.strip():
                    return res.stdout.strip()
                if "Free usage limit reached" in res.stderr or "Free usage limit reached" in res.stdout:
                    try:
                        import quota_manager
                        quota_manager.record_exhaustion(m, reason="Free usage limit reached")
                    except Exception:
                        pass
            except Exception as e:
                sys.stderr.write(f"[-] Fleet model {m} failed: {e}\n")
                continue

    # 5. Local Ollama fallback (strictly opt-in via AMASE_ALLOW_LOCAL_LLM=1 to prevent 100%+ CPU stalls)
    allow_local = os.getenv("AMASE_ALLOW_LOCAL_LLM", "0") in ("1", "true", "True")
    if allow_local:
        ollama_content = query_ollama(prompt, system_prompt, timeout=timeout)
        if ollama_content.strip():
            return ollama_content.strip()

    sys.stderr.write("[-] All free fleet options exhausted.\n")
    return ""


if __name__ == "__main__":
    test_prompt = "Say hello in one word."
    print(query_fleet(test_prompt))
