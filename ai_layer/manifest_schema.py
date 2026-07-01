"""Configuration Hello / Path Manifest parser.

Converts a Configuration Hello JSON (from client + path + middleboxes)
into a normalized StarShield engine context dict.

Rules:
- Missing fields get safe defaults (never crash).
- Extra fields are silently ignored.
- Missing important fields produce warnings, not exceptions.
"""
import warnings


_DEFAULTS = {
    "mtu": 1500,
    "rtt_ms": 50,
    "loss_pct": 0.0,
    "connection": "full",
    "environment": "production",
    "fallback": False,
    "middlebox": {
        "present": False,
        "blocks_unknown_keyshare": False,
        "clienthello_size_limit": False,
        "legacy_tls12": False,
    },
}

_IMPORTANT_FIELDS = ["path.mtu", "path.rtt_ms", "deployment.environment"]


def parse_manifest(manifest: dict) -> dict:
    """Parse a Configuration Hello manifest → normalized manifest dict."""
    if not isinstance(manifest, dict):
        warnings.warn("manifest must be a dict; using empty defaults.")
        manifest = {}

    path = manifest.get("path", {})
    deployment = manifest.get("deployment", {})
    mbs = manifest.get("middleboxes", [])
    mb_raw = mbs[0] if mbs else {}

    missing = []
    if "mtu" not in path:
        missing.append("path.mtu")
    if "rtt_ms" not in path:
        missing.append("path.rtt_ms")
    if "environment" not in deployment:
        missing.append("deployment.environment")
    if missing:
        warnings.warn(f"Configuration Hello missing fields {missing}; using defaults.")

    mb = {
        "present": bool(mb_raw.get("present", False)),
        "blocks_unknown_keyshare": bool(mb_raw.get("blocks_unknown_keyshare", False)),
        "clienthello_size_limit": bool(mb_raw.get("clienthello_size_limit", False)),
        "legacy_tls12": bool(mb_raw.get("legacy_tls12_behavior", False)),
    }

    # If no middlebox listed but blocks flag set, infer present
    if mb["blocks_unknown_keyshare"] or mb["clienthello_size_limit"] or mb["legacy_tls12"]:
        mb["present"] = True

    return {
        "mtu": int(path.get("mtu", _DEFAULTS["mtu"])),
        "rtt_ms": float(path.get("rtt_ms", _DEFAULTS["rtt_ms"])),
        "loss_pct": float(path.get("packet_loss_pct", _DEFAULTS["loss_pct"])),
        "connection": str(path.get("connection_state", _DEFAULTS["connection"])),
        "environment": str(deployment.get("environment", _DEFAULTS["environment"])),
        "fallback": bool(deployment.get("fallback_enabled", _DEFAULTS["fallback"])),
        "middlebox": mb,
    }


def manifest_to_context(manifest: dict) -> dict:
    """Parse manifest and return a StarShield engine-compatible context dict."""
    norm = parse_manifest(manifest)
    ctx = {
        "mtu": norm["mtu"],
        "rtt_ms": norm["rtt_ms"],
        "loss_pct": norm["loss_pct"],
        "connection": norm["connection"],
        "environment": norm["environment"],
        "fallback": norm["fallback"],
    }
    if norm["middlebox"]["present"]:
        ctx["middlebox"] = norm["middlebox"]
    return ctx
