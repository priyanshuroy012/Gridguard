import argparse
import csv
import math
import random
import time
from datetime import datetime, timezone

try:
    import requests
except ImportError:
    requests = None

LIMIT_WATTS = 5000.0
NOMINAL_VOLTAGE = 230.0


def cyclical_hour(hour: float):
    rad = 2 * math.pi * (hour / 24.0)
    return round(math.sin(rad), 4), round(math.cos(rad), 4)


def simulate_reading(mode: str, hour: float, prev_total: float):
    """Generates a single snapshot of the 4-device winter circuit."""
    # Base noise
    voltage = NOMINAL_VOLTAGE + random.gauss(0, 2.5)
    temp_c = round(10.0 + 4.0 * math.sin(2 * math.pi * (hour - 9) / 24.0) + random.gauss(0, 0.5), 1)

    if mode == "normal":
        # Staggered winter loads staying safely under 4,200 W
        geyser = 2000.0 if (6 <= hour <= 9 and random.random() < 0.35) else 0.0
        heater1 = 1500.0 if (hour >= 19 or hour <= 8) else (750.0 if random.random() < 0.3 else 0.0)
        heater2 = 1200.0 if (heater1 == 0 and random.random() < 0.4) else 0.0
        ev = 1800.0 if (1 <= hour <= 5 and geyser == 0 and random.random() < 0.4) else 0.0

    elif mode == "overload_spike":
        # Correlated evening/morning peak pushing past the 5,000 W MCB limit
        geyser = 2000.0 + random.uniform(-40, 60)
        heater1 = 1500.0 + random.uniform(-30, 50)
        heater2 = 1200.0 + random.uniform(-30, 40)
        ev = 1800.0 + random.uniform(-50, 50)
        voltage = NOMINAL_VOLTAGE - random.uniform(8, 16)

    elif mode == "voltage_sag":
        # Grid brownout / peak sag with heavy resistive heating
        geyser = 1950.0
        heater1 = 1500.0
        heater2 = 1100.0
        ev = 0.0
        voltage = random.uniform(182.0, 194.0)

    else:
        raise ValueError(f"Unknown mode: {mode}")

    # Small sensor jitter on active devices
    devices = {
        "geyser_bath": round(max(0.0, geyser + (random.gauss(0, 15) if geyser > 0 else 0)), 1),
        "heater_room1": round(max(0.0, heater1 + (random.gauss(0, 15) if heater1 > 0 else 0)), 1),
        "heater_room2": round(max(0.0, heater2 + (random.gauss(0, 15) if heater2 > 0 else 0)), 1),
        "ev_charger": round(max(0.0, ev + (random.gauss(0, 15) if ev > 0 else 0)), 1),
    }

    total_watts = round(sum(devices.values()), 1)
    # Keep normal baseline strictly below overload territory
    if mode == "normal" and total_watts > 4200:
        devices["geyser_bath"] = 0.0
        total_watts = round(sum(devices.values()), 1)

    watts_delta_30s = round(total_watts - prev_total, 1)
    active_high_load_count = sum(1 for w in devices.values() if w > 1000.0)
    voltage = round(voltage, 1)
    voltage_deviation = round(abs(NOMINAL_VOLTAGE - voltage), 1)
    hour_sin, hour_cos = cyclical_hour(hour)

    return {
        "ts": int(time.time()),
        "mode": mode,
        "hour": round(hour, 2),
        "devices": devices,
        "total_circuit_watts": total_watts,
        "watts_delta_30s": watts_delta_30s,
        "active_high_load_count": active_high_load_count,
        "voltage": voltage,
        "voltage_deviation": voltage_deviation,
        "temp_c": temp_c,
        "hour_sin": hour_sin,
        "hour_cos": hour_cos,
    }


def generate_baseline(rows: int, out_path: str):
    prev_total = 1500.0
    fieldnames = [
        "ts", "hour", "total_circuit_watts", "watts_delta_30s",
        "active_high_load_count", "voltage", "voltage_deviation",
        "temp_c", "hour_sin", "hour_cos",
    ]
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for i in range(rows):
            hour = (i * 0.1) % 24.0
            row = simulate_reading("normal", hour, prev_total)
            prev_total = row["total_circuit_watts"]
            writer.writerow({k: row[k] for k in fieldnames})
    print(f"[OK] Wrote {rows} normal baseline rows to {out_path}")


def stream_live(mode: str, interval: float, count: int, endpoint: str | None):
    prev_total = 1500.0
    now_hour = datetime.now(timezone.utc).astimezone().hour
    for i in range(count):
        payload = simulate_reading(mode, now_hour, prev_total)
        prev_total = payload["total_circuit_watts"]
        print(
            f"[{i+1}/{count}] mode={mode:<14} total={payload['total_circuit_watts']:>6.1f}W "
            f"volt={payload['voltage']:>5.1f}V active_high={payload['active_high_load_count']}"
        )
        if endpoint:
            if requests is None:
                raise RuntimeError("Install requests (`pip install requests`) to POST live telemetry.")
            resp = requests.post(endpoint, json=payload, timeout=5)
            print(f"    -> POST {resp.status_code}: {resp.text[:140]}")
        time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="GridGuard Winter Circuit Telemetry Simulator")
    parser.add_argument("--generate-baseline", type=int, default=0, help="Generate N normal rows to CSV")
    parser.add_argument("--out", type=str, default="normal_baseline.csv", help="Output CSV path")
    parser.add_argument("--mode", choices=["normal", "overload_spike", "voltage_sag"], default="normal")
    parser.add_argument("--interval", type=float, default=2.0, help="Seconds between live events")
    parser.add_argument("--count", type=int, default=10, help="Number of events to emit")
    parser.add_argument("--endpoint", type=str, default=None, help="API Gateway POST /telemetry URL")
    args = parser.parse_args()

    if args.generate_baseline > 0:
        generate_baseline(args.generate_baseline, args.out)
    else:
        stream_live(args.mode, args.interval, args.count, args.endpoint)