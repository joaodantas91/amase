#!/usr/bin/env python3
"""
AMASE Provider- and Runner-Agnostic Model Registry.

Discovers available models from installed agent runners and local services,
overlays user metadata from project config, and resolves per-persona candidate
lists according to an explicit routing policy. No provider is hardcoded as
"pro" and no single runner is required.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

SCHEMA_VERSION = 3
SUPPORTED_ROLES = (
    "builder",
    "pm",
    "scout",
    "sentinel",
    "designer",
    "reviewer",
    "researcher",
    "coordinator",
)
CACHE_TTL_SECONDS = 900

DEFAULT_PREFER_TIERS = {
    "free": ["free", "local"],
    "local": ["local", "free"],
    "paid": ["paid", "unknown"],
    "balanced": ["free", "local", "paid", "unknown"],
}


class SchemaVersionError(ValueError):
    """Raised when a project config is missing or uses an unsupported schema."""


def _cache_path() -> str:
    return os.environ.get("AMASE_MODEL_CACHE_FILE") or os.path.expanduser(
        "~/.amase/cache/model_registry.json"
    )


def _resolve_bin(env_var: str, binary_name: str, fallback_path: str) -> str:
    env_val = os.getenv(env_var)
    if env_val:
        return os.path.expanduser(env_val)
    which_val = shutil.which(binary_name)
    if which_val:
        return which_val
    return os.path.expanduser(fallback_path)


def config_path_for(repo_dir: str | None = None) -> str:
    repo = os.path.abspath(repo_dir or os.getcwd())
    return os.path.join(repo, ".amase", "config.json")


def load_config(path_or_repo: str | None = None, *, require_v3: bool = True) -> dict:
    """
    Load project config from a config path or repo directory.

    With require_v3=True (default), any existing config whose schema_version is
    not SCHEMA_VERSION raises SchemaVersionError. Missing config returns {}.
    """
    target = path_or_repo or os.getcwd()
    if os.path.isdir(target) or not target.endswith(".json"):
        cfg_path = config_path_for(target)
    else:
        cfg_path = target
    if not os.path.exists(cfg_path):
        return {}
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        raise SchemaVersionError(f"Failed to parse config {cfg_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise SchemaVersionError(f"Invalid config {cfg_path}: expected a JSON object")
    version = data.get("schema_version")
    if require_v3 and version != SCHEMA_VERSION:
        raise SchemaVersionError(
            f"Unsupported config schema v{version} in {cfg_path}; AMASE requires schema "
            f"v{SCHEMA_VERSION}. Back up the old file (e.g. mv {cfg_path} {cfg_path}.v2.bak) "
            "and recreate governance with 'amase init'."
        )
    return data


def schema_error_message(cfg_path: str, version) -> str:
    return (
        f"Unsupported config schema v{version} in {cfg_path}; AMASE requires schema "
        f"v{SCHEMA_VERSION}. Back up the old file (e.g. mv {cfg_path} {cfg_path}.v2.bak) "
        "and recreate governance with 'amase init'."
    )


def _is_free_model_id(model_id: str) -> bool:
    lowered = model_id.lower()
    parts = [p for p in lowered.split("/") if p]
    if not parts:
        return False
    last = parts[-1]
    return last == "free" or last.endswith("-free") or last.startswith("free-")


def split_variant(model_id: str) -> tuple[str, str | None]:
    """Split an OpenCode-style 'provider/model#variant' reference."""
    if "#" in model_id:
        base, variant = model_id.rsplit("#", 1)
        base = base.strip()
        variant = variant.strip()
        if base and variant:
            return base, variant
    return model_id.strip(), None


def _metadata_for(model_id: str, model_meta: dict | None) -> dict:
    """Merge base-model and exact model metadata overrides for a model ID."""
    if not isinstance(model_meta, dict):
        return {}
    base_id, _ = split_variant(model_id)
    base = model_meta.get(base_id) if isinstance(model_meta.get(base_id), dict) else {}
    exact = model_meta.get(model_id) if isinstance(model_meta.get(model_id), dict) else {}
    merged = dict(base)
    merged.update(exact)
    return merged


def _numeric_cost(cost) -> tuple[float | None, float | None]:
    if not isinstance(cost, dict):
        return None, None
    try:
        tin = float(cost["input"]) if "input" in cost else None
        tout = float(cost["output"]) if "output" in cost else None
    except (TypeError, ValueError):
        return None, None
    return tin, tout


def infer_tier(model_id: str, metadata: dict | None = None) -> str:
    metadata = metadata or {}
    explicit = str(metadata.get("tier") or "").strip().lower()
    if explicit == "local":
        return "free"
    if explicit in ("free", "paid"):
        return explicit
    base_id, _ = split_variant(model_id)
    if base_id.startswith("ollama/"):
        return "free"
    tin, tout = _numeric_cost(metadata.get("cost"))
    if tin is not None and tout is not None:
        if tin == 0 and tout == 0:
            return "free"
        return "paid"
    if _is_free_model_id(base_id):
        return "free"
    return "unknown"


def _parse_identity(model_id: str, metadata: dict | None = None) -> tuple[str, str, str]:
    metadata = metadata or {}
    base_id, _ = split_variant(model_id)
    runner = str(metadata.get("runner") or "").strip()
    provider = str(metadata.get("provider") or "").strip()
    model = str(metadata.get("model") or "").strip()
    if base_id.startswith("agy/"):
        runner = runner or "agy"
        provider = provider or "agy"
        model = model or base_id.split("/", 1)[1]
    elif base_id.startswith("ollama/"):
        runner = runner or "ollama"
        provider = provider or "ollama"
        model = model or base_id.split("/", 1)[1]
    else:
        runner = runner or "opencode"
        if "/" in base_id:
            prov, rest = base_id.split("/", 1)
            provider = provider or prov
            model = model or rest
        else:
            provider = provider or ""
            model = model or base_id
    return runner, provider, model


def build_entry(
    model_id: str,
    *,
    runner: str | None = None,
    metadata: dict | None = None,
    source: str = "discovered",
    available: bool = True,
) -> dict:
    meta = dict(metadata or {})
    if runner and "runner" not in meta:
        meta["runner"] = runner
    run, provider, model = _parse_identity(model_id, meta)
    tier = infer_tier(model_id, meta)
    local = bool(meta.get("local", run == "ollama" or model_id.startswith("ollama/")))
    capabilities = meta.get("capabilities")
    if not isinstance(capabilities, list):
        capabilities = []
    cost = meta.get("cost")
    if not isinstance(cost, dict):
        cost = None
    context = meta.get("context")
    if not isinstance(context, int):
        context = None
    variants = meta.get("variants") if isinstance(meta.get("variants"), list) else meta.get("efforts")
    if not isinstance(variants, list):
        variants = []
    variants = [str(v) for v in variants if str(v).strip()]
    base_id, variant = split_variant(model_id)
    if "tool_call" in meta:
        tool_call = bool(meta.get("tool_call"))
    elif capabilities:
        tool_call = "tools" in capabilities
    else:
        tool_call = None
    return {
        "id": model_id,
        "base_id": base_id,
        "variant": variant,
        "variants": variants,
        "name": str(meta.get("name") or model),
        "runner": run,
        "provider": provider,
        "model": model,
        "tier": tier,
        "local": local,
        "cost": cost,
        "context": context,
        "capabilities": capabilities,
        "tool_call": tool_call,
        "status": meta.get("status"),
        "source": source,
        "available": bool(available),
    }


def _load_cache() -> dict | None:
    path = _cache_path()
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("version") != 2:
            return None
        if time.time() < float(data.get("expires_at", 0)):
            runners = data.get("runners")
            metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
            if isinstance(runners, dict):
                return {"runners": runners, "metadata": metadata}
    except Exception:
        return None
    return None


def _save_cache(raw: dict) -> None:
    path = _cache_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = f"{path}.tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "version": 2,
                    "expires_at": time.time() + CACHE_TTL_SECONDS,
                    "runners": raw.get("runners", {}),
                    "metadata": raw.get("metadata", {}),
                },
                f,
                indent=2,
            )
        os.replace(tmp, path)
    except Exception:
        pass


def clear_cache() -> None:
    path = _cache_path()
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _extract_opencode_metadata(row: dict) -> tuple[str, dict] | None:
    """Convert one /api/model record into (model_id, metadata)."""
    if not isinstance(row, dict):
        return None
    provider = str(row.get("providerID") or "").strip()
    model = str(row.get("modelID") or row.get("id") or "").strip()
    if not provider or not model:
        return None
    model_type = row.get("type")
    if model_type not in (None, "", "chat"):
        return None
    if row.get("enabled") is False:
        return None
    meta: dict = {"name": str(row.get("name") or model)}

    variants: list[str] = []
    raw_variants = row.get("variants")
    if isinstance(raw_variants, list):
        for variant in raw_variants:
            if isinstance(variant, dict) and variant.get("id"):
                variants.append(str(variant["id"]))
            elif isinstance(variant, str) and variant.strip():
                variants.append(variant.strip())
    meta["variants"] = variants

    capabilities: list[str] = []
    caps = row.get("capabilities")
    if isinstance(caps, dict):
        if caps.get("tools"):
            capabilities.append("tools")
        inputs = caps.get("input") if isinstance(caps.get("input"), list) else []
        if "image" in inputs:
            capabilities.append("vision")
        if "pdf" in inputs:
            capabilities.append("pdf")
    if variants:
        capabilities.append("reasoning")
    meta["capabilities"] = capabilities
    if isinstance(caps, dict):
        meta["tool_call"] = bool(caps.get("tools"))

    raw_cost = row.get("cost")
    if isinstance(raw_cost, list) and raw_cost:
        raw_cost = raw_cost[0]
    if isinstance(raw_cost, dict) and "input" in raw_cost and "output" in raw_cost:
        try:
            cost: dict = {
                "input": float(raw_cost.get("input", 0)),
                "output": float(raw_cost.get("output", 0)),
            }
            cache_cost = raw_cost.get("cache")
            if isinstance(cache_cost, dict):
                cost["cache"] = {
                    "read": float(cache_cost.get("read", 0) or 0),
                    "write": float(cache_cost.get("write", 0) or 0),
                }
            meta["cost"] = cost
        except (TypeError, ValueError):
            pass

    limit = row.get("limit")
    if isinstance(limit, dict) and isinstance(limit.get("context"), int):
        meta["context"] = limit["context"]
    if row.get("status"):
        meta["status"] = str(row["status"])
    return f"{provider}/{model}", meta


def _discover_opencode_catalog() -> tuple[list[str], dict[str, dict]]:
    """Discover OpenCode models and rich metadata (variants/efforts, cost, limits)."""
    bin_path = _resolve_bin("OPENCODE_BIN", "opencode", "~/.bun/bin/opencode")
    if not (bin_path and os.path.exists(bin_path) and os.access(bin_path, os.X_OK)):
        return [], {}
    try:
        res = subprocess.run(
            [bin_path, "api", "get", "/api/model"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            rows = data.get("data") if isinstance(data, dict) else data
            if isinstance(rows, list):
                ids: list[str] = []
                metadata: dict[str, dict] = {}
                for row in rows:
                    parsed = _extract_opencode_metadata(row)
                    if not parsed:
                        continue
                    model_id, meta = parsed
                    if model_id not in metadata:
                        ids.append(model_id)
                    metadata[model_id] = meta
                if ids:
                    return list(dict.fromkeys(ids)), metadata
    except Exception:
        pass
    try:
        res = subprocess.run(
            [bin_path, "models"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode != 0:
            return [], {}
        models = []
        for line in res.stdout.splitlines():
            candidate = line.strip()
            if not candidate or candidate.startswith("-") or " " in candidate:
                continue
            models.append(candidate)
        return list(dict.fromkeys(models)), {}
    except Exception:
        return [], {}


def _discover_opencode() -> list[str]:
    ids, _ = _discover_opencode_catalog()
    return ids


def _discover_agy() -> list[str]:
    bin_path = _resolve_bin("AGY_BIN", "agy", "~/.local/bin/agy")
    if not (bin_path and os.path.exists(bin_path) and os.access(bin_path, os.X_OK)):
        return []
    try:
        res = subprocess.run(
            [bin_path, "models", "--output-format", "json"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return []
        data = json.loads(res.stdout)
        raw_ids: list[str] = []
        if isinstance(data, list):
            raw_ids = [
                str(m.get("model") or m.get("name") or "").strip()
                for m in data
                if isinstance(m, dict) and (m.get("model") or m.get("name"))
            ]
        elif isinstance(data, dict):
            raw_ids = [str(data.get("model") or data.get("name") or "").strip()]
        return list(dict.fromkeys(
            [m if m.startswith("agy/") else f"agy/{m}" for m in raw_ids if m]
        ))
    except Exception:
        return []


def _discover_ollama(host: str | None = None) -> list[str]:
    endpoint = (host or os.getenv("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
    try:
        req = urllib.request.Request(f"{endpoint}/api/tags")
        with urllib.request.urlopen(req, timeout=0.75) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return [
            f"ollama/{m['name']}"
            for m in data.get("models", [])
            if isinstance(m, dict) and m.get("name")
        ]
    except Exception:
        return []


def _discover_raw(use_cache: bool = True) -> dict:
    if use_cache:
        cached = _load_cache()
        if cached is not None:
            return cached
    opencode_ids, opencode_metadata = _discover_opencode_catalog()
    raw = {
        "runners": {
            "opencode": opencode_ids,
            "agy": _discover_agy(),
            "ollama": _discover_ollama(),
        },
        "metadata": opencode_metadata,
    }
    _save_cache(raw)
    return raw


def discover_models(
    config: dict | None = None,
    *,
    use_cache: bool = True,
    raw_override: dict | None = None,
) -> list[dict]:
    """Return normalized registry entries discovered from available runners plus configured overrides."""
    config = config or {}
    raw = raw_override if raw_override is not None else _discover_raw(use_cache=use_cache)
    if isinstance(raw, dict) and "runners" in raw and isinstance(raw.get("runners"), dict):
        runners = raw.get("runners") or {}
        discovered_meta = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
    else:
        runners = raw if isinstance(raw, dict) else {}
        discovered_meta = {}
    model_meta = config.get("models") if isinstance(config.get("models"), dict) else {}

    entries: dict[str, dict] = {}
    for runner, ids in runners.items():
        if not isinstance(ids, list):
            continue
        for model_id in ids:
            if not isinstance(model_id, str) or not model_id.strip():
                continue
            model_id = model_id.strip()
            merged_meta: dict = {}
            if isinstance(discovered_meta.get(model_id), dict):
                merged_meta.update(discovered_meta[model_id])
            cfg_meta = _metadata_for(model_id, model_meta)
            if cfg_meta:
                merged_meta.update(cfg_meta)
            entry_runner = runner if runner in ("opencode", "agy", "ollama") else None
            entries[model_id] = build_entry(
                model_id,
                runner=entry_runner,
                metadata=merged_meta,
                source="discovered",
                available=True,
            )

    configured_ids: set[str] = set(model_meta.keys())
    routing = config.get("persona_routing")
    if isinstance(routing, dict):
        for ids in routing.values():
            if isinstance(ids, list):
                for model_id in ids:
                    if isinstance(model_id, str) and model_id.strip():
                        configured_ids.add(model_id.strip())
    for model_id in sorted(configured_ids):
        if model_id in entries:
            continue
        meta = _metadata_for(model_id, model_meta)
        base_id, variant = split_variant(model_id)
        base_entry = entries.get(base_id)
        base_available = bool(base_entry and base_entry.get("available"))
        if variant and base_available and base_entry is not None:
            inherited_meta = {k: v for k, v in base_entry.items() if k in (
                "name", "provider", "model", "cost", "context", "capabilities", "variants", "tool_call", "status", "runner"
            )}
            inherited_meta.update(meta)
            meta = inherited_meta
        entries[model_id] = build_entry(
            model_id,
            metadata=meta,
            source="configured",
            available=bool(variant and base_available),
        )
    return sorted(entries.values(), key=lambda e: e["id"])


def _entry_category(entry: dict) -> str:
    if entry.get("local"):
        return "local"
    tier = entry.get("tier")
    if tier in ("free", "paid"):
        return tier
    return "unknown"


def resolve_candidates(
    role: str,
    config: dict,
    *,
    prefer_override: str | None = None,
    entries: list[dict] | None = None,
    use_cache: bool = True,
) -> list[str]:
    """
    Resolve ordered model IDs for a persona role.

    Explicit persona_routing entries always come first. When fallbacks are
    enabled (default), discovered models allowed by the routing policy are
    appended in preference order.
    """
    explicit: list[str] = []
    routing = config.get("persona_routing")
    if isinstance(routing, dict):
        for model_id in routing.get(role) or []:
            if isinstance(model_id, str) and model_id.strip():
                mid = model_id.strip()
                if mid not in explicit:
                    explicit.append(mid)

    policy = config.get("routing") if isinstance(config.get("routing"), dict) else {}
    allow_fallbacks = policy.get("allow_fallbacks", True)
    if explicit and not allow_fallbacks:
        return explicit

    prefer = str(prefer_override or os.getenv("AMASE_ROUTING_PREFER") or policy.get("prefer") or "free").lower()
    if prefer not in DEFAULT_PREFER_TIERS:
        prefer = "free"
    if prefer_override or os.getenv("AMASE_ROUTING_PREFER") or not isinstance(policy.get("allow_tiers"), list):
        allow_tiers = list(DEFAULT_PREFER_TIERS[prefer])
    else:
        allow_tiers = [str(t).lower() for t in policy.get("allow_tiers") if str(t).strip()]
        if not allow_tiers:
            allow_tiers = list(DEFAULT_PREFER_TIERS[prefer])

    if not allow_fallbacks:
        return explicit

    if entries is None:
        entries = discover_models(config, use_cache=use_cache)

    rank = {tier: idx for idx, tier in enumerate(allow_tiers)}
    local_allowed = bool(policy.get("allow_local_llm")) or bool(config.get("allow_local_llm")) or os.getenv("AMASE_ALLOW_LOCAL_LLM", "").lower() in ("1", "true", "yes")
    allowed_providers = {
        str(p).strip().lower()
        for p in (policy.get("allow_providers") or [])
        if str(p).strip()
    }
    pool = []
    for entry in entries:
        if not entry.get("available") or entry.get("source") != "discovered":
            continue
        if entry.get("tool_call") is False:
            continue
        if allowed_providers and str(entry.get("provider") or "").lower() not in allowed_providers:
            continue
        category = _entry_category(entry)
        if category == "local" and not local_allowed:
            continue
        if category not in rank:
            continue
        if entry["id"] in explicit:
            continue
        pool.append(entry)
    def _pool_cost(entry: dict) -> float:
        tin, tout = _numeric_cost(entry.get("cost"))
        if tin is None and tout is None:
            return float("inf")
        return (tin or 0.0) + (tout or 0.0)

    pool.sort(key=lambda e: (rank[_entry_category(e)], _pool_cost(e), e["id"]))

    resolved = list(explicit)
    for entry in pool:
        if entry["id"] not in resolved:
            resolved.append(entry["id"])
    return resolved


def validate_models(config: dict, entries: list[dict] | None = None, *, use_cache: bool = True) -> list[str]:
    """Return human-readable warnings for configured model/routing drift."""
    if entries is None:
        entries = discover_models(config, use_cache=use_cache)
    warnings: list[str] = []
    discovered_available = {e["id"] for e in entries if e.get("source") == "discovered" and e.get("available")}
    model_meta = config.get("models") if isinstance(config.get("models"), dict) else {}

    configured: set[str] = set(model_meta.keys())
    routing = config.get("persona_routing")
    if isinstance(routing, dict):
        for ids in routing.values():
            if isinstance(ids, list):
                for model_id in ids:
                    if isinstance(model_id, str) and model_id.strip():
                        configured.add(model_id.strip())

    if not discovered_available:
        warnings.append(
            "No models discovered from installed runners/providers; explicit persona_routing entries will be attempted as-is."
        )
    entries_by_id = {e["id"]: e for e in entries}
    for model_id in sorted(configured):
        base_id, variant = split_variant(model_id)
        if base_id not in discovered_available:
            warnings.append(f"Configured model '{model_id}' is not currently discovered/available.")
        else:
            base_entry = entries_by_id.get(base_id) or {}
            available_variants = [str(v) for v in base_entry.get("variants") or []]
            if variant and available_variants and variant not in available_variants:
                warnings.append(
                    f"Configured model '{model_id}' uses unsupported variant '{variant}' "
                    f"(available efforts: {', '.join(available_variants)})."
                )
            if model_id in model_meta:
                entry = entries_by_id.get(model_id)
                if entry and entry.get("runner") not in ("opencode", "agy", "ollama", "http"):
                    warnings.append(f"Configured model '{model_id}' has unknown runner '{entry.get('runner')}'.")

    return warnings


def describe_model(model_id: str, config: dict | None = None) -> dict:
    config = config or {}
    model_meta = config.get("models") if isinstance(config.get("models"), dict) else {}
    meta = _metadata_for(model_id, model_meta)
    return build_entry(model_id, metadata=meta, source="configured")


def get_model_entry(model_id: str, config: dict | None = None, *, use_cache: bool = True) -> dict:
    """Return the richest known registry entry for a model (discovered metadata + config overrides)."""
    config = config or {}
    base_id, _ = split_variant(model_id)
    try:
        entries = discover_models(config, use_cache=use_cache)
        for entry in entries:
            if entry["id"] == base_id:
                return entry
    except Exception:
        pass
    return describe_model(model_id, config)


def estimate_cost_usd(
    model_id: str,
    tokens_in: int,
    tokens_out: int,
    config: dict | None = None,
    *,
    use_cache: bool = True,
) -> float:
    """Estimate USD cost using registry cost metadata (input/output per million tokens)."""
    config = config or {}
    model_meta = config.get("models") if isinstance(config.get("models"), dict) else {}
    meta = _metadata_for(model_id, model_meta)
    tin, tout = _numeric_cost(meta.get("cost"))
    if tin is None or tout is None:
        entry = get_model_entry(model_id, config, use_cache=use_cache)
        tin, tout = _numeric_cost(entry.get("cost"))
    if tin is None or tout is None:
        return 0.0
    try:
        return round((float(tokens_in) * tin + float(tokens_out) * tout) / 1_000_000.0, 6)
    except (TypeError, ValueError):
        return 0.0


def runner_for_model(model_id: str, config: dict | None = None) -> str:
    return describe_model(model_id, config)["runner"]


def _print_schema_error(exc: Exception) -> int:
    sys.stderr.write(f"[-] {exc}\n")
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AMASE Model Registry")
    parser.add_argument("--repo", default=os.getcwd(), help="Repository directory")
    parser.add_argument("--config", default="", help="Explicit config.json path")
    sub = parser.add_subparsers(dest="command")

    list_p = sub.add_parser("list", help="List discovered/configured models")
    list_p.add_argument("--json", action="store_true")
    list_p.add_argument("--refresh", action="store_true")
    list_p.add_argument("--tier", choices=("free", "paid", "local", "unknown"), default="")
    list_p.add_argument("--provider", default="")
    list_p.add_argument("--role", default="")

    resolve_p = sub.add_parser("resolve", help="Resolve candidate model IDs for a role")
    resolve_p.add_argument("--role", required=True)
    resolve_p.add_argument("--prefer", default="")
    resolve_p.add_argument("--json", action="store_true")

    runner_p = sub.add_parser("runner", help="Print runner for a model ID")
    runner_p.add_argument("--model", required=True)
    runner_p.add_argument("--json", action="store_true")

    validate_p = sub.add_parser("validate", help="Validate config model routing")
    validate_p.add_argument("--json", action="store_true")

    cost_p = sub.add_parser("cost", help="Estimate USD cost for model token usage")
    cost_p.add_argument("--model", required=True)
    cost_p.add_argument("--tokens-in", type=int, default=0)
    cost_p.add_argument("--tokens-out", type=int, default=0)
    cost_p.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 1

    config_target = args.config or args.repo
    try:
        config = load_config(config_target, require_v3=True) if os.path.exists(
            args.config or config_path_for(args.repo)
        ) else {}
    except SchemaVersionError as exc:
        return _print_schema_error(exc)

    if args.command == "list":
        entries = discover_models(config, use_cache=not args.refresh)
        if args.role:
            candidates = resolve_candidates(args.role, config, entries=entries)
            by_id = {e["id"]: e for e in entries}
            ordered = []
            for model_id in candidates:
                ordered.append(by_id.get(model_id) or build_entry(model_id, source="configured", available=False))
            entries = ordered
        if args.tier:
            if args.tier == "local":
                entries = [e for e in entries if e.get("local")]
            else:
                entries = [e for e in entries if e.get("tier") == args.tier]
        if args.provider:
            entries = [e for e in entries if e.get("provider") == args.provider]
        if args.json:
            print(json.dumps(entries, indent=2))
        else:
            for entry in entries:
                flags = [entry["runner"], entry["tier"], entry["source"]]
                if entry["local"]:
                    flags.append("local")
                if not entry["available"]:
                    flags.append("unavailable")
                details = []
                if entry.get("variants"):
                    details.append("efforts=" + "/".join(entry["variants"]))
                tin, tout = _numeric_cost(entry.get("cost"))
                if tin is not None and tout is not None:
                    details.append(f"cost=${tin:g}/${tout:g}")
                if entry.get("context"):
                    details.append(f"ctx={entry['context']}")
                suffix = f" {' '.join(details)}" if details else ""
                print(f"{entry['id']} [{', '.join(flags)}]{suffix}")
        return 0

    if args.command == "resolve":
        candidates = resolve_candidates(
            args.role,
            config,
            prefer_override=args.prefer or None,
        )
        if args.json:
            print(json.dumps(candidates))
        else:
            for model_id in candidates:
                print(model_id)
        if not candidates:
            sys.stderr.write(f"[-] No candidate models resolved for role '{args.role}'.\n")
            return 2
        return 0

    if args.command == "runner":
        entry = describe_model(args.model, config)
        if args.json:
            print(json.dumps(entry, indent=2))
        else:
            print(entry["runner"])
        return 0

    if args.command == "validate":
        try:
            entries = discover_models(config, use_cache=False)
            warnings = validate_models(config, entries)
        except SchemaVersionError as exc:
            return _print_schema_error(exc)
        if args.json:
            print(json.dumps({"ok": not warnings, "warnings": warnings}, indent=2))
        else:
            if warnings:
                for warning in warnings:
                    print(f"[WARN] {warning}")
            else:
                print("[PASS] Model routing configuration is valid.")
        return 1 if warnings else 0

    if args.command == "cost":
        cost_usd = estimate_cost_usd(args.model, args.tokens_in, args.tokens_out, config)
        if args.json:
            print(json.dumps({"model": args.model, "tokens_in": args.tokens_in, "tokens_out": args.tokens_out, "cost_usd": cost_usd}))
        else:
            print(f"{cost_usd:.6f}")
        return 0

    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(0)
