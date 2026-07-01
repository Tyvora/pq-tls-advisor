"""Train the StarShield AI RandomForestClassifier.

Reads ai_layer/artifacts/training_data.csv.
Saves model and artifacts to ai_layer/artifacts/.

Usage:
    python ai_layer/train.py
"""
import sys, os, json
from collections import Counter

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

ARTIFACTS = os.path.join(ROOT, "ai_layer", "artifacts")

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import classification_report
import joblib


def main():
    csv_path = os.path.join(ARTIFACTS, "training_data.csv")
    if not os.path.exists(csv_path):
        print(f"ERROR: {csv_path} not found. Run generate_training_data.py first.")
        sys.exit(1)

    print("Loading training data...")
    df = pd.read_csv(csv_path)
    print(f"  ✓ {len(df)} rows, {len(df.columns)} columns")

    label_cols = ["label_config", "label_verdict", "label_combined"]
    feature_cols = [c for c in df.columns if c not in label_cols]

    # Decide training label: prefer label_combined if balanced enough
    comb_dist = Counter(df["label_combined"])
    min_count  = min(comb_dist.values())
    max_count  = max(comb_dist.values())
    imbalance  = max_count / max(min_count, 1)

    if imbalance <= 10 and len(comb_dist) <= 12:
        train_label = "label_combined"
        print(f"\nUsing label_combined ({len(comb_dist)} classes, imbalance ratio {imbalance:.1f}x)")
    else:
        train_label = "label_config"
        print(f"\nUsing label_config (label_combined too imbalanced: {imbalance:.1f}x with {len(comb_dist)} classes)")

    X = df[feature_cols].values
    y_raw = df[train_label].values

    le = LabelEncoder()
    y  = le.fit_transform(y_raw)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y)

    print(f"\nTraining RandomForestClassifier (300 trees)...")
    clf = RandomForestClassifier(
        n_estimators=300,
        random_state=42,
        class_weight="balanced",
        min_samples_leaf=2,
        n_jobs=-1,
    )
    clf.fit(X_train, y_train)
    print("  ✓ Training complete")

    y_pred  = clf.predict(X_test)
    agreement = (y_pred == y_test).mean()
    print(f"\n  ✓ Agreement with StarShield decision engine: {agreement*100:.1f}%")

    # Feature importance (top 10)
    importances = sorted(
        zip(feature_cols, clf.feature_importances_),
        key=lambda x: -x[1]
    )
    print(f"  ✓ Top signal: {importances[0][0]} (importance: {importances[0][1]:.3f})")
    print("\n  Top 10 features:")
    for name, imp in importances[:10]:
        bar = "█" * int(imp * 40)
        print(f"    {name:<40} {imp:.3f}  {bar}")

    print(f"\n  ⚠ Warning: This measures agreement with the StarShield rule-based")
    print(f"    decision engine, not real-world deployment accuracy.")

    # Save artifacts
    model_path  = os.path.join(ARTIFACTS, "starshield_ai.pkl")
    le_path     = os.path.join(ARTIFACTS, "label_encoder.pkl")
    fcols_path  = os.path.join(ARTIFACTS, "feature_columns.json")
    report_path = os.path.join(ARTIFACTS, "training_report.json")

    joblib.dump(clf, model_path)
    joblib.dump(le,  le_path)

    with open(fcols_path, "w", encoding="utf-8") as f:
        json.dump(feature_cols, f, indent=2)

    label_dist = {k: int(v) for k, v in Counter(df[train_label]).items()}
    report = {
        "train_label":   train_label,
        "n_scenarios":   len(df),
        "n_features":    len(feature_cols),
        "n_classes":     len(le.classes_),
        "classes":       list(le.classes_),
        "agreement_pct": round(agreement * 100, 2),
        "label_distribution": label_dist,
        "top_features":  [{"name": n, "importance": round(i, 4)} for n, i in importances[:10]],
        "model_params": {
            "n_estimators":   300,
            "random_state":   42,
            "class_weight":   "balanced",
            "min_samples_leaf": 2,
        },
        "warning": (
            "This measures agreement with the StarShield rule-based decision engine, "
            "not real-world deployment accuracy."
        ),
    }
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"\nArtifacts saved → ai_layer/artifacts/")
    print(f"    starshield_ai.pkl      — trained model")
    print(f"    label_encoder.pkl      — label encoder")
    print(f"    feature_columns.json   — feature list")
    print(f"    training_report.json   — full report")


if __name__ == "__main__":
    main()
