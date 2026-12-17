#!/usr/bin/env python3
"""
AMASE Model Fleet Invocation Helper
Executes prompts against the configured routed model fleet.
Headless, fast, zero GUI tab popups.
1. Dispatches HTTP requests directly to provider endpoints configured in config/fleet.yaml.
2. Falls back to direct Groq API if key is present.
3. Falls back to GitHub Models (models.github.ai) using GITHUB_TOKEN or gh CLI.
4. Gracefully falls back to headless OpenCode CLI (nemotron-3.5-lightning-free, etc.).
5. Falls back to Local Ollama daemon (localhost:11434) when AMASE_ALLOW_LOCAL_LLM=1.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

try:
    import yaml
except ImportError:
    yaml = None

def _resolve_bin(env_var: str, binary_name: str, fallback_path: str) -> str:
    """Resolve a CLI binary from env var, PATH (shutil.which), or expanded fallback."""
    env_val = os.getenv(env_var)
    if env_val:
        return env_val
    which_val = shutil.which(binary_name)
    if which_val:
        return which_val
    return os.path.expanduser(fallback_path)


OPENCODE_BIN = _resolve_bin("OPENCODE_BIN", "opencode", "~/.bun/bin/opencode")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
GITHUB_MODELS_URL = os.getenv("GITHUB_MODELS_URL", "https://models.github.ai/inference/chat/completions")
GROQ_API_URL = os.getenv("GROQ_API_URL", "https://api.groq.com/openai/v1/chat/completions")
OPENROUTER_API_URL = os.getenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1/chat/completions")
KILO_API_URL = os.getenv("KILO_API_URL", "https://api.kilo.ai/api/gateway")
MISTRAL_API_URL = os.getenv("MISTRAL_API_URL", "https://api.mistral.ai/v1")
OPENCODE_ZEN_API_URL = os.getenv("OPENCODE_ZEN_API_URL", "https://opencode.ai/zen/v1")
USER_FLEET_CONFIG_PATH = os.path.expanduser("~/.amase/fleet.yaml")
FLEET_CONFIG_PATH = os.getenv(
    "AMASE_FLEET_CONFIG",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "fleet.yaml"),
)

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
        agy_bin = _resolve_bin("AGY_BIN", "agy", "~/.local/bin/agy")
        if os.path.exists(agy_bin) and os.access(agy_bin, os.X_OK):
            res = subprocess.run(
                [agy_bin, "models", "--output-format", "json"],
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


FREE_MODELS: list[str] = []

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


def _read_dotenv_value(var_name: str) -> str:
    """Read an environment variable from the repository .env file if present."""
    env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
    if not os.path.exists(env_path):
        return ""
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if stripped.startswith(f"{var_name}="):
                    val = stripped.split("=", 1)[1].strip().strip('"\'')
                    if val and not val.startswith("your_"):
                        return val
    except Exception:
        pass
    return ""


def _resolve_api_key(api_key_spec: str) -> str:
    """Resolve an API key specification (e.g. 'os.environ/NVIDIA_API_KEY') to its secret value."""
    if not api_key_spec:
        return ""
    if api_key_spec.startswith("os.environ/"):
        var_name = api_key_spec.split("/", 1)[1].strip()
        if not var_name:
            return ""
        val = os.getenv(var_name, "")
        if val and not val.startswith("your_"):
            return val
        dotenv_val = _read_dotenv_value(var_name)
        if dotenv_val:
            return dotenv_val
        if var_name in ("GITHUB_TOKEN", "GH_TOKEN"):
            return get_github_token()
        return ""
    return api_key_spec


def _parse_fleet_yaml_fallback(raw: str) -> dict:
    """Minimal stdlib YAML parser for config/fleet.yaml when PyYAML is unavailable."""
    data: dict = {"model_list": [], "router_settings": {"fallbacks": [], "model_group_alias": {}}}
    section = ""
    subsection = ""
    current_entry: dict | None = None
    in_litellm_params = False

    for raw_line in raw.splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()

        if indent == 0 and stripped.endswith(":"):
            section = stripped[:-1]
            subsection = ""
            in_litellm_params = False
            continue

        if section == "model_list":
            if stripped.startswith("- model_name:"):
                name = stripped.split(":", 1)[1].strip().strip('"\'')
                current_entry = {"model_name": name, "litellm_params": {}}
                data["model_list"].append(current_entry)
                in_litellm_params = False
            elif stripped == "litellm_params:" and current_entry is not None:
                in_litellm_params = True
            elif in_litellm_params and current_entry is not None and ":" in stripped:
                k, v = stripped.split(":", 1)
                current_entry["litellm_params"][k.strip()] = v.strip().strip('"\'')
        elif section == "router_settings":
            if indent == 2 and stripped.endswith(":"):
                subsection = stripped[:-1]
            elif subsection == "fallbacks" and stripped.startswith("- ") and ":" in stripped:
                item = stripped[2:].strip()
                k, v = item.split(":", 1)
                v = v.strip()
                if v.startswith("[") and v.endswith("]"):
                    items = [x.strip().strip('"\'') for x in v[1:-1].split(",") if x.strip()]
                    data["router_settings"]["fallbacks"].append({k.strip().strip('"\''): items})
            elif subsection == "model_group_alias" and ":" in stripped:
                k, v = stripped.split(":", 1)
                data["router_settings"]["model_group_alias"][k.strip().strip('"\'')] = v.strip().strip('"\'')

    return data


def load_fleet_config(config_path: str | None = None) -> dict:
    """Load fleet YAML configuration from disk."""
    if config_path:
        path = config_path
    elif os.getenv("AMASE_FLEET_CONFIG"):
        path = os.getenv("AMASE_FLEET_CONFIG")
    elif os.path.exists(USER_FLEET_CONFIG_PATH):
        path = USER_FLEET_CONFIG_PATH
    else:
        path = FLEET_CONFIG_PATH
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        if yaml is not None:
            parsed = yaml.safe_load(raw)
            return parsed if isinstance(parsed, dict) else {}
        return _parse_fleet_yaml_fallback(raw)
    except Exception as e:
        sys.stderr.write(f"[-] Failed to load fleet config {path}: {e}\n")
        return {}


def _chat_completions_url(base_url: str) -> str:
    """Normalize a provider base URL to its /chat/completions endpoint."""
    base = base_url.strip().rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return f"{base}/chat/completions"


def _resolve_provider_endpoint(litellm_params: dict) -> tuple[str, str, str]:
    """
    Resolve (provider_type, endpoint_url, wire_model) from a YAML litellm_params entry.
    Returns ('ollama', host, model), ('http', endpoint_url, wire_model), or ('', '', model).
    """
    raw_model = str(litellm_params.get("model") or "").strip()
    api_base = str(litellm_params.get("api_base") or "").strip()

    if raw_model.startswith("ollama/"):
        return "ollama", api_base or OLLAMA_HOST, raw_model.split("/", 1)[1]

    if api_base:
        wire_model = raw_model.split("/", 1)[1] if raw_model.startswith("openai/") else raw_model
        return "http", _chat_completions_url(api_base), wire_model

    if raw_model.startswith("groq/"):
        return "http", _chat_completions_url(GROQ_API_URL), raw_model.split("/", 1)[1]

    if raw_model.startswith("openrouter/"):
        return "http", _chat_completions_url(OPENROUTER_API_URL), raw_model.split("/", 1)[1]

    return "", "", raw_model


def dispatch_provider_http(
    endpoint_url: str,
    model: str,
    api_key: str,
    prompt: str,
    system_prompt: str = "",
    timeout: int = 15,
    model_label: str = "",
) -> str:
    """Send an OpenAI-compatible chat completion HTTP request directly to a provider endpoint."""
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 2048,
    }

    headers = {
        "Content-Type": "application/json",
        "User-Agent": "AMASE/1.0",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        endpoint_url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            usage = data.get("usage", {})
            LAST_USAGE["tokens_in"] = usage.get("prompt_tokens", 0)
            LAST_USAGE["tokens_out"] = usage.get("completion_tokens", 0)
            LAST_USAGE["model"] = model_label or model
            msg = data["choices"][0]["message"]
            content = msg.get("content") or msg.get("reasoning_content") or ""
            return content.strip()
    except Exception as e:
        sys.stderr.write(f"[-] Direct provider HTTP failed ({endpoint_url}): {e}\n")
        return ""


def query_fleet_yaml(
    prompt: str,
    system_prompt: str = "",
    model_hint: str | None = None,
    config_path: str | None = None,
    timeout: int = 15,
) -> str:
    """
    Dispatch a prompt directly to provider HTTP endpoints configured in config/fleet.yaml
    without routing through a localhost LiteLLM proxy.
    """
    cfg = load_fleet_config(config_path)
    model_list = cfg.get("model_list") or []
    if not isinstance(model_list, list) or not model_list:
        return ""

    models_by_name: dict[str, dict] = {}
    for entry in model_list:
        if isinstance(entry, dict) and entry.get("model_name"):
            models_by_name[str(entry["model_name"])] = entry

    router = cfg.get("router_settings") or {}
    aliases = router.get("model_group_alias") or {}
    target = model_hint or "scout-fleet"
    if isinstance(aliases, dict) and target in aliases:
        target = str(aliases[target])

    candidates: list[str] = []
    fallbacks = router.get("fallbacks") or []
    if isinstance(fallbacks, list):
        for fb_map in fallbacks:
            if isinstance(fb_map, dict) and target in fb_map:
                fb_list = fb_map[target]
                if isinstance(fb_list, list):
                    candidates.extend(str(m) for m in fb_list)

    if target not in candidates:
        candidates.insert(0, target)

    # Append remaining configured HTTP providers as secondary fallbacks
    for name in models_by_name:
        if name not in candidates:
            candidates.append(name)

    allow_local = os.getenv("AMASE_ALLOW_LOCAL_LLM", "0") in ("1", "true", "True")

    for name in candidates:
        entry = models_by_name.get(name)
        if not entry:
            continue
        params = entry.get("litellm_params") or {}
        if not isinstance(params, dict):
            continue

        ptype, endpoint_url, wire_model = _resolve_provider_endpoint(params)
        if ptype == "ollama":
            if not allow_local:
                continue
            out = query_ollama(prompt, system_prompt, model=wire_model, host=endpoint_url, timeout=timeout)
            if out.strip():
                return out.strip()
        elif ptype == "http":
            api_key = _resolve_api_key(str(params.get("api_key") or ""))
            if not api_key:
                continue
            out = dispatch_provider_http(
                endpoint_url=endpoint_url,
                model=wire_model,
                api_key=api_key,
                prompt=prompt,
                system_prompt=system_prompt,
                timeout=timeout,
                model_label=name,
            )
            if out:
                return out

    return ""


def _fleet_yaml_alias_names() -> set[str]:
    """Return model group aliases declared in the user fleet.yaml, if any."""
    try:
        cfg = load_fleet_config()
    except Exception:
        return set()
    names: set[str] = set()
    for entry in cfg.get("model_list") or []:
        if isinstance(entry, dict) and entry.get("model_name"):
            names.add(str(entry["model_name"]))
    return names


def _query_agy_json(model_id: str, prompt: str, system_prompt: str = "", timeout: int = 60) -> str:
    """Invoke the agy CLI adapter for a model ID prefixed with 'agy/'."""
    agy_bin = _resolve_bin("AGY_BIN", "agy", "~/.local/bin/agy")
    if not (agy_bin and os.path.exists(agy_bin) and os.access(agy_bin, os.X_OK)):
        return ""
    pro_model = model_id[4:] if model_id.startswith("agy/") else model_id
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
            capture_output=True,
            text=True,
            timeout=min(timeout, 45),
        )
        if res.returncode == 0 and res.stdout.strip():
            text, tokens_in, tokens_out = parse_agy_json_output(res.stdout)
            if text:
                LAST_USAGE["tokens_in"] = tokens_in
                LAST_USAGE["tokens_out"] = tokens_out
                LAST_USAGE["model"] = f"agy/{pro_model}"
                return text
    except Exception as exc:
        sys.stderr.write(f"[-] agy runner query failed for {model_id}: {exc}\n")
    return ""


def _query_opencode_chat(model_id: str, prompt: str, system_prompt: str = "", timeout: int = 60) -> str:
    """Invoke the OpenCode CLI adapter headlessly for a model ID."""
    if not (os.path.exists(OPENCODE_BIN) and os.access(OPENCODE_BIN, os.X_OK)):
        return ""
    try:
        import quota_manager
        available, reason = quota_manager.check_quota(model_id)
        if not available:
            sys.stderr.write(f"[-] Skipping {model_id}: {reason}\n")
            return ""
    except Exception:
        pass
    combined_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
    try:
        res = subprocess.run(
            [OPENCODE_BIN, "run", "--model", model_id, combined_prompt],
            capture_output=True,
            text=True,
            timeout=min(timeout, 60),
        )
        if res.returncode == 0 and res.stdout.strip():
            LAST_USAGE["tokens_in"] = 0
            LAST_USAGE["tokens_out"] = 0
            LAST_USAGE["model"] = model_id
            return res.stdout.strip()
        combined_err = f"{res.stderr or ''}\n{res.stdout or ''}"
        if any(token in combined_err.lower() for token in ("free usage limit reached", "rate_limit_exceeded", "insufficient_quota", "quota exceeded")):
            try:
                import quota_manager
                quota_manager.record_exhaustion(model_id, reason="rate_limit_exceeded")
            except Exception:
                pass
    except Exception as exc:
        sys.stderr.write(f"[-] OpenCode runner query failed for {model_id}: {exc}\n")
    return ""


def _invoke_chat_model(model_id: str, config: dict, prompt: str, system_prompt: str = "", timeout: int = 60) -> str:
    """Dispatch a single model ID through the adapter matching its declared/discovered runner."""
    try:
        import model_registry
        runner = model_registry.runner_for_model(model_id, config)
    except Exception:
        runner = "agy" if model_id.startswith("agy/") else ("ollama" if model_id.startswith("ollama/") else "opencode")
    if model_id.startswith("agy/"):
        runner = "agy"
    elif model_id.startswith("ollama/"):
        runner = "ollama"
    if runner == "agy":
        return _query_agy_json(model_id, prompt, system_prompt=system_prompt, timeout=timeout)
    if runner == "ollama":
        allow_local = os.getenv("AMASE_ALLOW_LOCAL_LLM", "0") in ("1", "true", "True") or bool(config.get("allow_local_llm"))
        if not allow_local:
            return ""
        local_model = model_id.split("/", 1)[1] if "/" in model_id else model_id
        return query_ollama(prompt, system_prompt, model=local_model, timeout=min(timeout, 45))
    if runner == "opencode":
        return _query_opencode_chat(model_id, prompt, system_prompt=system_prompt, timeout=timeout)
    return ""


def query_fleet(
    prompt: str,
    system_prompt: str = "",
    model_hint: str = None,
    title: str = "",
    timeout: int = 60,
    role: str = None,
) -> str:
    """
    Query a model through the provider-agnostic runner adapters.

    When the current project has a schema v3 config, persona candidates are
    resolved from persona_routing + routing policy and executed via each
    model's declared runner. Legacy fleet.yaml aliases remain supported as an
    explicit provider catalog.
    """
    if model_hint and model_hint.startswith("agy/"):
        out = _query_agy_json(model_hint, prompt, system_prompt=system_prompt, timeout=timeout)
        if out:
            return out

    cfg_path = os.path.join(os.getcwd(), ".amase", "config.json")
    cfg = None
    if os.path.exists(cfg_path):
        try:
            import model_registry
            cfg = model_registry.load_config(cfg_path, require_v3=True)
        except Exception as exc:
            sys.stderr.write(f"[-] {exc}\n")
            return ""

    if cfg is not None:
        try:
            import model_registry
            alias_names = _fleet_yaml_alias_names()
            if model_hint and model_hint in alias_names:
                out = query_fleet_yaml(
                    prompt,
                    system_prompt=system_prompt,
                    model_hint=model_hint,
                    timeout=min(timeout, 20),
                )
                if out:
                    return out
            candidates: list[str] = []
            if model_hint and model_hint not in alias_names:
                candidates.append(model_hint)
            if role:
                for candidate in model_registry.resolve_candidates(
                    role,
                    cfg,
                    prefer_override=os.getenv("AMASE_ROUTING_PREFER") or None,
                ):
                    if candidate not in candidates:
                        candidates.append(candidate)
            elif not candidates:
                for candidate in model_registry.resolve_candidates(
                    "",
                    cfg,
                    prefer_override=os.getenv("AMASE_ROUTING_PREFER") or None,
                ):
                    if candidate not in candidates:
                        candidates.append(candidate)
            if candidates:
                for candidate in candidates:
                    out = _invoke_chat_model(candidate, cfg, prompt, system_prompt=system_prompt, timeout=timeout)
                    if out:
                        return out
                sys.stderr.write("[-] All resolved model candidates failed.\n")
                return ""
        except Exception as exc:
            sys.stderr.write(f"[-] Model routing failed: {exc}\n")
            return ""

    return _query_fleet_legacy(prompt, system_prompt=system_prompt, model_hint=model_hint, title=title, timeout=timeout)


def _query_fleet_legacy(prompt: str, system_prompt: str = "", model_hint: str = None, title: str = "", timeout: int = 60) -> str:
    """
    Query the free model pool with automatic failover across direct YAML provider HTTP,
    direct Groq API, GitHub Models, OpenCode CLI, and Local Ollama.
    Runs headlessly in the background with zero tab popups.
    """
    # 1. Direct provider HTTP dispatch from config/fleet.yaml (no localhost proxy)
    yaml_content = query_fleet_yaml(
        prompt,
        system_prompt=system_prompt,
        model_hint=model_hint,
        timeout=min(timeout, 20),
    )
    if yaml_content:
        return yaml_content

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

        candidate_models = []
        try:
            import model_registry
            if model_hint:
                candidate_models.append(model_hint)
            for candidate in model_registry.resolve_candidates(
                "",
                {},
                prefer_override=os.getenv("AMASE_ROUTING_PREFER") or None,
                use_cache=True,
            ):
                if candidate not in candidate_models:
                    candidate_models.append(candidate)
        except Exception:
            candidate_models = []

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
