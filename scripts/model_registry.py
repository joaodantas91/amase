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


def infer_tier(model_id: str, metadata: dict | None = None) -> str:
    metadata = metadata or {}
    explicit = str(metadata.get("tier") or "").strip().lower()
    if explicit == "local":
        return "free"
    if explicit in ("free", "paid"):
        return explicit
    if model_id.startswith("ollama/") or _is_free_model_id(model_id):
        return "free"
    return "unknown"


def _parse_identity(model_id: str, metadata: dict | None = None) -> tuple[str, str, str]:
    metadata = metadata or {}
    runner = str(metadata.get("runner") or "").strip()
    provider = str(metadata.get("provider") or "").strip()
    model = str(metadata.get("model") or "").strip()
    if model_id.startswith("agy/"):
        runner = runner or "agy"
        provider = provider or "agy"
        model = model or model_id.split("/", 1)[1]
    elif model_id.startswith("ollama/"):
        runner = runner or "ollama"
        provider = provider or "ollama"
        model = model or model_id.split("/", 1)[1]
    else:
        runner = runner or "opencode"
        if "/" in model_id:
            prov, rest = model_id.split("/", 1)
            provider = provider or prov
            model = model or rest
        else:
            provider = provider or ""
            model = model or model_id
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
    return {
        "id": model_id,
        "runner": run,
        "provider": provider,
        "model": model,
        "tier": tier,
        "local": local,
        "cost": cost,
        "context": context,
        "capabilities": capabilities,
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
        if data.get("version") != 1:
            return None
        if time.time() < float(data.get("expires_at", 0)):
            raw = data.get("runners")
            return raw if isinstance(raw, dict) else None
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
                {"version": 1, "expires_at": time.time() + CACHE_TTL_SECONDS, "runners": raw},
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


def _discover_opencode() -> list[str]:
    bin_path = _resolve_bin("OPENCODE_BIN", "opencode", "~/.bun/bin/opencode")
    if not (bin_path and os.path.exists(bin_path) and os.access(bin_path, os.X_OK)):
        return []
    try:
        res = subprocess.run(
            [bin_path, "models"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode != 0:
            return []
        models = []
        for line in res.stdout.splitlines():
            candidate = line.strip()
            if not candidate or candidate.startswith("-") or " " in candidate:
                continue
            models.append(candidate)
        return list(dict.fromkeys(models))
    except Exception:
        return []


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
    raw = {
        "opencode": _discover_opencode(),
        "agy": _discover_agy(),
        "ollama": _discover_ollama(),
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
    model_meta = config.get("models") if isinstance(config.get("models"), dict) else {}

    entries: dict[str, dict] = {}
    for runner, ids in raw.items():
        if not isinstance(ids, list):
            continue
        for model_id in ids:
            if not isinstance(model_id, str) or not model_id.strip():
                continue
            model_id = model_id.strip()
            meta = model_meta.get(model_id) if isinstance(model_meta.get(model_id), dict) else {}
            entry_runner = runner if runner in ("opencode", "agy", "ollama") else None
            entries[model_id] = build_entry(
                model_id,
                runner=entry_runner,
                metadata=meta,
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
        meta = model_meta.get(model_id) if isinstance(model_meta.get(model_id), dict) else {}
        entries[model_id] = build_entry(
            model_id,
            metadata=meta,
            source="configured",
            available=False,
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
    pool = []
    for entry in entries:
        if not entry.get("available") or entry.get("source") != "discovered":
            continue
        category = _entry_category(entry)
        if category == "local" and not local_allowed:
            continue
        if category not in rank:
            continue
        if entry["id"] in explicit:
            continue
        pool.append(entry)
    pool.sort(key=lambda e: (rank[_entry_category(e)], e["id"]))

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
    for model_id in sorted(configured):
        if model_id not in discovered_available:
            warnings.append(f"Configured model '{model_id}' is not currently discovered/available.")
        elif model_id in model_meta:
            entry = next((e for e in entries if e["id"] == model_id), None)
            if entry and entry.get("runner") not in ("opencode", "agy", "ollama", "http"):
                warnings.append(f"Configured model '{model_id}' has unknown runner '{entry.get('runner')}'.")

    return warnings


def describe_model(model_id: str, config: dict | None = None) -> dict:
    config = config or {}
    model_meta = config.get("models") if isinstance(config.get("models"), dict) else {}
    meta = model_meta.get(model_id) if isinstance(model_meta.get(model_id), dict) else {}
    return build_entry(model_id, metadata=meta, source="configured")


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

    resolve_p = sub.add_parser("resolve", help="Resolve candidate model IDs for a role")
    resolve_p.add_argument("--role", required=True)
    resolve_p.add_argument("--prefer", default="")
    resolve_p.add_argument("--json", action="store_true")

    runner_p = sub.add_parser("runner", help="Print runner for a model ID")
    runner_p.add_argument("--model", required=True)
    runner_p.add_argument("--json", action="store_true")

    validate_p = sub.add_parser("validate", help="Validate config model routing")
    validate_p.add_argument("--json", action="store_true")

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
        if args.json:
            print(json.dumps(entries, indent=2))
        else:
            for entry in entries:
                flags = [entry["runner"], entry["tier"], entry["source"]]
                if entry["local"]:
                    flags.append("local")
                if not entry["available"]:
                    flags.append("unavailable")
                print(f"{entry['id']} [{', '.join(flags)}]")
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

    return 1


if __name__ == "__main__":
    sys.exit(main())
