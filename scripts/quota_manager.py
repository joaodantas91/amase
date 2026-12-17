#!/usr/bin/env python3
"""
AMASE Quota & Rate Limit Cache Manager
Persists provider quota exhaustion state across tasks and workers with TTL.
Prevents cycling through known-exhausted models and wasting minutes.
"""

import sys
import os
import re
import json
import time
import argparse
from pathlib import Path

DEFAULT_CACHE_DIR = os.path.expanduser("~/.amase/cache")
DEFAULT_CACHE_FILE = os.path.join(DEFAULT_CACHE_DIR, "quota.json")
DEFAULT_TTL_SECONDS = 900  # 15 minutes
DEFAULT_INVALID_MODEL_TTL_SECONDS = 86400  # 24 hours
INVALID_MODEL_KEY_PREFIX = "model:"

_INVALID_MODEL_RE = re.compile(
    r"(invalid[_ ]model|model[_ ]not[_ ]found|ProviderModelNotFoundError|"
    r"unknown[_ ]model|model.*does not exist|not a valid model|unsupported model)",
    re.IGNORECASE,
)


def invalid_model_key(model_name: str) -> str:
    """Return canonical cache key for a negative-cached invalid model."""
    return f"{INVALID_MODEL_KEY_PREFIX}{model_name.strip()}"


def is_invalid_model_error(reason: str) -> bool:
    """Return True if reason text describes an invalid or missing model error."""
    return bool(_INVALID_MODEL_RE.search(reason or ""))


def model_key(model_name: str) -> str:
    """Return the cooldown cache key for a specific model."""
    return f"cooldown:{model_name.strip()}"


def normalize_provider(model_name: str) -> str:
    """Extract canonical provider key (first path segment) from model string."""
    model = model_name.strip()
    if "/" in model:
        return model.split("/", 1)[0].lower()
    return model.lower()


def load_cache(cache_file: str = DEFAULT_CACHE_FILE) -> dict:
    if not os.path.exists(cache_file):
        return {}
    try:
        with open(cache_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_cache(data: dict, cache_file: str = DEFAULT_CACHE_FILE) -> None:
    os.makedirs(os.path.dirname(cache_file), exist_ok=True)
    temp_file = f"{cache_file}.tmp.{os.getpid()}"
    try:
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(temp_file, cache_file)
    except Exception as e:
        if os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except OSError:
                pass
        sys.stderr.write(f"Failed to save quota cache: {e}\n")


def _remaining_minutes(entry: dict | None, now: float) -> int | None:
    """Return remaining cooldown minutes if entry is active, else None."""
    if not entry:
        return None
    expires_at = entry.get("expires_at", 0)
    if now < expires_at:
        remaining_sec = int(expires_at - now)
        return max(1, (remaining_sec + 59) // 60)
    return None


def check_quota(model_name: str, cache_file: str = DEFAULT_CACHE_FILE) -> tuple[bool, str]:
    """Returns (is_available, message). If available, returns (True, "")."""
    model = model_name.strip()
    cache = load_cache(cache_file)
    now = time.time()

    mkey = invalid_model_key(model)
    model_entry = cache.get(mkey)
    model_rem = _remaining_minutes(model_entry, now)
    if model_rem is not None:
        reason = model_entry.get("reason", "invalid_model")
        return False, f"Model '{model}' is negative-cached ({reason}). {model_rem}m remaining."

    mcooldown = cache.get(model_key(model))
    mcooldown_rem = _remaining_minutes(mcooldown, now)
    if mcooldown_rem is not None:
        reason = mcooldown.get("reason", "rate_limit_exceeded")
        return False, f"Model '{model}' quota cooling down ({reason}). {mcooldown_rem}m remaining."

    provider = normalize_provider(model)
    prov_entry = cache.get(provider)
    prov_rem = _remaining_minutes(prov_entry, now)
    if prov_rem is not None and prov_entry.get("type") == "provider":
        reason = prov_entry.get("reason", "quota exhausted")
        return False, f"Provider '{provider}' quota cooling down ({reason}). {prov_rem}m remaining."

    return True, ""


def record_invalid_model(
    model_name: str,
    reason: str = "invalid_model",
    ttl: int = DEFAULT_INVALID_MODEL_TTL_SECONDS,
    cache_file: str = DEFAULT_CACHE_FILE,
) -> None:
    """Negative-cache an invalid or missing model without blocking its provider pool."""
    model = model_name.strip()
    provider = normalize_provider(model)
    mkey = invalid_model_key(model)
    cache = load_cache(cache_file)
    now = time.time()
    cache[mkey] = {
        "type": "invalid_model",
        "provider": provider,
        "model": model,
        "exhausted_at": now,
        "expires_at": now + ttl,
        "ttl_seconds": ttl,
        "reason": reason,
    }
    save_cache(cache, cache_file)
    print(f"[i] Negative-cached invalid model '{model}' (ttl: {ttl // 60}m).")


def record_exhaustion(
    model_name: str,
    reason: str = "quota_exhausted",
    ttl: int | None = None,
    cache_file: str = DEFAULT_CACHE_FILE,
    provider_wide: bool = False,
) -> None:
    if is_invalid_model_error(reason):
        effective_ttl = DEFAULT_INVALID_MODEL_TTL_SECONDS if ttl is None else ttl
        record_invalid_model(model_name, reason=reason, ttl=effective_ttl, cache_file=cache_file)
        return

    effective_ttl = DEFAULT_TTL_SECONDS if ttl is None else ttl
    provider = normalize_provider(model_name)
    cache = load_cache(cache_file)
    now = time.time()
    expires_at = now + effective_ttl
    key = provider if provider_wide else model_key(model_name)
    cache[key] = {
        "type": "provider" if provider_wide else "model",
        "provider": provider,
        "model": model_name,
        "exhausted_at": now,
        "expires_at": expires_at,
        "ttl_seconds": effective_ttl,
        "reason": reason,
    }
    save_cache(cache, cache_file)
    scope = f"provider '{provider}'" if provider_wide else f"model '{model_name}'"
    print(f"[i] Registered quota exhaustion for {scope} (cooldown: {effective_ttl // 60}m).")


def clear_cache(provider: str | None = None, cache_file: str = DEFAULT_CACHE_FILE) -> None:
    if not os.path.exists(cache_file):
        print("[i] Quota cache is empty.")
        return
    if provider:
        cache = load_cache(cache_file)
        target_keys = {
            provider,
            model_key(provider),
            invalid_model_key(provider),
        }
        removed = []
        for key in list(cache.keys()):
            entry = cache.get(key) or {}
            if key in target_keys:
                removed.append(key)
            elif "/" not in provider and entry.get("provider") == normalize_provider(provider):
                removed.append(key)
        for key in removed:
            del cache[key]
        if removed:
            save_cache(cache, cache_file)
            print(f"[i] Cleared quota cooldown for '{provider}'.")
        else:
            print(f"[i] Model/provider '{provider}' not found in cache.")
    else:
        save_cache({}, cache_file)
        print("[i] Cleared all quota cooldowns.")


def print_status(cache_file: str = DEFAULT_CACHE_FILE) -> None:
    cache = load_cache(cache_file)
    now = time.time()
    active = {}
    for prov, data in cache.items():
        if data.get("expires_at", 0) > now:
            rem = int(data["expires_at"] - now)
            active[prov] = f"{rem // 60}m {rem % 60}s ({data.get('reason', 'exhausted')})"
    if not active:
        print("[i] All providers available (no active quota cooldowns).")
    else:
        print("[!] Active Quota Cooldowns:")
        for prov, info in active.items():
            print(f"  • {prov}: cooling down for {info}")


def main():
    parser = argparse.ArgumentParser(description="AMASE Quota Cache Manager")
    parser.add_argument("--check", metavar="MODEL", help="Check if model provider is quota-exhausted or invalid")
    parser.add_argument("--record", metavar="MODEL", help="Record quota exhaustion for model provider")
    parser.add_argument("--record-invalid", metavar="MODEL", help="Negative-cache an invalid or missing model")
    parser.add_argument("--reason", default=None, help="Reason for exhaustion or invalid model")
    parser.add_argument("--provider-wide", action="store_true", help="Record exhaustion for the entire provider credential")
    parser.add_argument("--ttl", type=int, default=None, help="TTL in seconds (default 900s for quota, 86400s for invalid model)")
    parser.add_argument("--clear", nargs="?", const="", help="Clear cooldown for provider/model or all")
    parser.add_argument("--status", action="store_true", help="Print active quota cooldowns")
    parser.add_argument("--file", default=DEFAULT_CACHE_FILE, help="Custom cache file path")

    args = parser.parse_args()

    if args.check:
        avail, msg = check_quota(args.check, args.file)
        if not avail:
            prefix = "[INVALID_MODEL]" if msg.startswith("Model ") else "[QUOTA_EXHAUSTED]"
            print(f"{prefix} {msg}")
            sys.exit(1)
        sys.exit(0)
    elif args.record_invalid:
        reason = args.reason if args.reason is not None else "invalid_model"
        ttl = args.ttl if args.ttl is not None else DEFAULT_INVALID_MODEL_TTL_SECONDS
        record_invalid_model(args.record_invalid, reason, ttl, args.file)
        sys.exit(0)
    elif args.record:
        reason = args.reason if args.reason is not None else "rate_limit_exceeded"
        record_exhaustion(args.record, reason, args.ttl, args.file, provider_wide=args.provider_wide)
        sys.exit(0)
    elif args.clear is not None:
        prov = args.clear if args.clear != "" else None
        clear_cache(prov, args.file)
        sys.exit(0)
    elif args.status:
        print_status(args.file)
        sys.exit(0)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
