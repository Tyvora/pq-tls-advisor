"""Generate training data for the StarShield AI layer.

Uses engine.decision.recommend() as the teacher.
Saves results to ai_layer/artifacts/training_data.csv.

Usage:
    python ai_layer/generate_training_data.py
    python ai_layer/generate_training_data.py --n 10000
"""
import sys, os, argparse, csv, itertools, random

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine.decision import recommend
from ai_layer.kb_features import extract_features

ARTIFACTS = os.path.join(ROOT, "ai_layer", "artifacts")
os.makedirs(ARTIFACTS, exist_ok=True)
OUT_CSV = os.path.join(ARTIFACTS, "training_data.csv")


def _build_scenarios(n: int) -> list:
    """Generate n diverse scenario dicts sampling from realistic ranges."""
    mtus        = [576, 1280, 1400, 1450, 1480, 1492, 1500]
    rtts        = [0, 5, 10, 20, 50, 80, 100, 150, 200, 300, 500, 600]
    losses      = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0]
    envs        = ["production", "internal", "testbed"]
    conns       = ["full", "resumed"]
    mb_present  = [True, False]
    mb_block    = [True, False]
    mb_size     = [True, False]
    mb_legacy   = [True, False]
    fallbacks   = [True, False]

    # Full grid (order matters for reproducibility)
    grid = list(itertools.product(mtus, rtts, losses, envs, conns,
                                  mb_present, mb_block, mb_size, mb_legacy, fallbacks))

    # Constraint: middlebox flags only meaningful when mb_present=True
    grid = [s for s in grid
            if s[5] is True or (s[6] is False and s[7] is False and s[8] is False)]

    random.seed(42)
    if len(grid) >= n:
        return random.sample(grid, n)
    # If grid is smaller than n, repeat with replacement
    return [random.choice(grid) for _ in range(n)]


def _to_context(row: tuple) -> dict:
    mtu, rtt, loss, env, conn, mb_p, mb_b, mb_s, mb_l, fb = row
    ctx: dict = {
        "mtu": mtu,
        "rtt_ms": rtt,
        "loss_pct": loss,
        "environment": env,
        "connection": conn,
        "fallback": fb,
    }
    if mb_p:
        ctx["middlebox"] = {
            "present": True,
            "blocks_unknown_keyshare": mb_b,
            "clienthello_size_limit": mb_s,
            "legacy_tls12": mb_l,
        }
    return ctx


def main():
    parser = argparse.ArgumentParser(description="Generate StarShield AI training data")
    parser.add_argument("--n", type=int, default=5000, help="Number of scenarios (default: 5000)")
    args = parser.parse_args()

    print(f"Generating {args.n} training scenarios from StarShield engine...")
    scenarios = _build_scenarios(args.n)

    rows = []
    for i, s in enumerate(scenarios, 1):
        ctx = _to_context(s)
        result = recommend(ctx)
        rec = result.get("recommended")
        verdict = result.get("verdict", "unknown")
        if rec is None:
            continue
        features = extract_features(ctx)
        row = dict(features)
        row["label_config"]   = rec
        row["label_verdict"]  = verdict
        row["label_combined"] = f"{rec}__{verdict}"
        rows.append(row)

        if i % 500 == 0 or i == args.n:
            print(f"  {i:>5}/{args.n} scenarios generated", end="\r")

    print(f"\n  ✓ {len(rows)}/{args.n} scenarios generated  →  {OUT_CSV}")

    if not rows:
        print("ERROR: No rows generated.", file=sys.stderr)
        sys.exit(1)

    fieldnames = list(rows[0].keys())
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    # Label distribution
    from collections import Counter
    cfg_dist  = Counter(r["label_config"]   for r in rows)
    comb_dist = Counter(r["label_combined"] for r in rows)
    print("\nLabel distribution — label_config:")
    for label, count in sorted(cfg_dist.items()):
        print(f"    {label}: {count} ({100*count/len(rows):.1f}%)")
    print(f"\nLabel distribution — label_combined ({len(comb_dist)} classes):")
    for label, count in sorted(comb_dist.items(), key=lambda x: -x[1]):
        print(f"    {label}: {count} ({100*count/len(rows):.1f}%)")


if __name__ == "__main__":
    main()
