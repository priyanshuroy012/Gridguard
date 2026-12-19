import json
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from sim import simulate_reading

FEATURES = [
    "total_circuit_watts",
    "watts_delta_30s",
    "active_high_load_count",
    "voltage_deviation",
    "hour_sin",
    "hour_cos",
]


def explain_reading(reading: dict, stats: dict) -> list[str]:
    """Computes per-feature z-scores and returns the top 2 human-readable drivers."""
    z_scores = []
    for feat in ("total_circuit_watts", "watts_delta_30s", "active_high_load_count", "voltage_deviation"):
        mean = stats[feat]["mean"]
        std = stats[feat]["std"] or 1.0
        z = (reading[feat] - mean) / std
        z_scores.append((abs(z), z, feat, reading[feat]))

    z_scores.sort(reverse=True, key=lambda x: x[0])
    reasons = []
    for _, z, feat, val in z_scores[:2]:
        if feat == "total_circuit_watts":
            reasons.append(f"Circuit load {val:.0f} W ({z:+.1f}SD vs normal baseline)")
        elif feat == "active_high_load_count":
            reasons.append(f"{int(val)} high-draw appliances active simultaneously ({z:+.1f}SD)")
        elif feat == "voltage_deviation":
            reasons.append(f"Voltage deviation {val:.1f} V from 230 V ({z:+.1f}SD)")
        elif feat == "watts_delta_30s":
            reasons.append(f"Rapid load climb {val:+.0f} W/30s ({z:+.1f}SD)")
    return reasons


def main():
    df = pd.read_csv("normal_baseline.csv")
    X = df[FEATURES]

    model = IsolationForest(
        n_estimators=100,
        contamination=0.03,
        random_state=42,
    )
    model.fit(X)

    # Save baseline stats for zero-black-box z-score explanations in Lambda
    stats = {
        feat: {"mean": float(df[feat].mean()), "std": float(df[feat].std())}
        for feat in FEATURES
    }

    joblib.dump(model, "iforest.joblib")
    with open("baseline_stats.json", "w") as f:
        json.dump(stats, f, indent=2)

    print("[OK] Saved iforest.joblib and baseline_stats.json\n")

    # Sanity check across all 3 modes
    for mode in ("normal", "overload_spike", "voltage_sag"):
        sample_scores = []
        flagged = 0
        trials = 20
        for _ in range(trials):
            r = simulate_reading(mode, hour=20.5, prev_total=2200.0)
            vec = pd.DataFrame([[r[c] for c in FEATURES]], columns=FEATURES)
            score = float(model.decision_function(vec)[0])
            sample_scores.append(score)
            is_alert = ( (r["total_circuit_watts"] > 4800.0)
                        or (r["voltage"] < 195.0) 
                        or (score < -0.05))
            if is_alert:
                flagged += 1
        avg_score = np.mean(sample_scores)
        print(f"Mode={mode:<14} | Flagged={flagged:>2}/{trials} | Avg score={avg_score:+.4f}")

        if mode != "normal":
            r = simulate_reading(mode, hour=20.5, prev_total=2200.0)
            print("  Sample explanation:", "; ".join(explain_reading(r, stats)))


if __name__ == "__main__":
    main()