#!/usr/bin/env python3
"""
Simulated Multi-Channel Sensor Monitor Prototype (SWYNEX Task 04)
Processes synthetic sensor telemetry (voltage, current, temperature),
evaluates threshold constraints, maps virtual hardware pins/buses,
and generates auditable output CSV + validation logs.
"""

import csv
import json
import sys
import os
from datetime import datetime

VIRTUAL_PIN_MAP = {
    "voltage": {
        "channel": "ADC1_CH0",
        "pin": "GPIO36 (VP)",
        "bus": "Analog Front-End (Voltage Divider 10:1)",
        "unit": "V (synthetic practice units)",
        "valid_range": (0.0, 120.0)
    },
    "current": {
        "channel": "ADC1_CH3",
        "pin": "GPIO39 (VN)",
        "bus": "Analog Front-End (Hall-Effect Shunt)",
        "unit": "A (synthetic practice units)",
        "valid_range": (0.0, 100.0)
    },
    "temperature": {
        "channel": "I2C0_SDA/SCL",
        "pin": "GPIO21 (SDA) / GPIO22 (SCL) @ 0x48",
        "bus": "I2C Digital Bus (400 kHz)",
        "unit": "degC (synthetic practice units)",
        "valid_range": (-40.0, 125.0)
    }
}

STATUS_LED_PIN = "GPIO2 (Onboard Alert LED)"
UART_LOG_PORT = "UART0 (GPIO1 TX / GPIO3 RX @ 115200 bps)"

REQUIRED_FIELDS = ["sample_id", "timestamp", "sensor", "value", "threshold", "status"]
ALLOWED_SENSORS = set(VIRTUAL_PIN_MAP.keys())
ALLOWED_STATUSES = {"open", "pending", "closed"}


def evaluate_record(row, row_num):
    """Validate and process a single sensor telemetry record."""
    if not row:
        raise ValueError(f"Row {row_num}: Empty record encountered.")

    # Check missing fields or blank values without silent replacement
    for field in REQUIRED_FIELDS:
        if field not in row or row[field] is None or str(row[field]).strip() == "":
            raise ValueError(f"Row {row_num} ({row.get('sample_id', 'UNKNOWN')}): Missing required field '{field}'.")

    sample_id = str(row["sample_id"]).strip()
    timestamp = str(row["timestamp"]).strip()
    sensor = str(row["sensor"]).strip().lower()
    status = str(row["status"]).strip().lower()

    # Validate ISO-8601 UTC timestamp
    try:
        datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise ValueError(f"Row {row_num} ({sample_id}): Invalid ISO-8601 timestamp '{timestamp}'.")

    # Validate sensor channel
    if sensor not in ALLOWED_SENSORS:
        raise ValueError(f"Row {row_num} ({sample_id}): Unsupported sensor '{sensor}'. Expected one of {sorted(ALLOWED_SENSORS)}.")

    # Validate workflow status
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"Row {row_num} ({sample_id}): Invalid status '{status}'. Expected one of {sorted(ALLOWED_STATUSES)}.")

    # Validate numeric value and threshold
    try:
        value = float(row["value"])
        threshold = float(row["threshold"])
    except (ValueError, TypeError):
        raise ValueError(f"Row {row_num} ({sample_id}): Non-numeric value ('{row['value']}') or threshold ('{row['threshold']}').")

    # Enforce physical/simulated transducer bounds
    min_val, max_val = VIRTUAL_PIN_MAP[sensor]["valid_range"]
    if not (min_val <= value <= max_val):
        raise ValueError(
            f"Row {row_num} ({sample_id}): Constraint violation — {sensor} value {value} outside valid bounds [{min_val}, {max_val}]."
        )
    if threshold <= 0:
        raise ValueError(
            f"Row {row_num} ({sample_id}): Constraint violation — threshold {threshold} must be > 0."
        )

    # Evaluate threshold state and virtual hardware output
    breached = value > threshold
    alert_state = "ALERT_HIGH" if breached else "NORMAL"
    led_state = "HIGH (ON)" if breached else "LOW (OFF)"
    hw = VIRTUAL_PIN_MAP[sensor]

    return {
        "sample_id": sample_id,
        "timestamp": timestamp,
        "sensor": sensor,
        "virtual_interface": hw["channel"],
        "virtual_pin": hw["pin"],
        "value": int(value) if value.is_integer() else value,
        "threshold": int(threshold) if threshold.is_integer() else threshold,
        "delta": round(value - threshold, 2),
        "alert_state": alert_state,
        "gpio2_led": led_state,
        "status": status
    }


def process_csv(input_path, output_path):
    """Read input CSV, process all records, and write working output CSV."""
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input file not found: {input_path}")

    if os.path.getsize(input_path) == 0:
        raise ValueError(f"Input file '{input_path}' is empty (0 bytes).")

    with open(input_path, mode="r", encoding="utf-8", newline="") as infile:
        reader = csv.DictReader(infile)
        if reader.fieldnames is None:
            raise ValueError(f"Input file '{input_path}' contains no header row.")

        missing_cols = [f for f in REQUIRED_FIELDS if f not in reader.fieldnames]
        if missing_cols:
            raise ValueError(f"Missing required CSV columns: {missing_cols}")

        rows = list(reader)
        if len(rows) == 0:
            raise ValueError(f"Input file '{input_path}' has headers but 0 data records.")

    processed_rows = []
    for idx, row in enumerate(rows, start=2):
        processed_rows.append(evaluate_record(row, idx))

    out_fields = [
        "sample_id", "timestamp", "sensor", "virtual_interface", "virtual_pin",
        "value", "threshold", "delta", "alert_state", "gpio2_led", "status"
    ]
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, mode="w", encoding="utf-8", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(processed_rows)

    alert_count = sum(1 for r in processed_rows if r["alert_state"] == "ALERT_HIGH")
    normal_count = len(processed_rows) - alert_count
    print(f"[OK] Processed {len(processed_rows)} records from '{input_path}' -> '{output_path}'")
    print(f"[SUMMARY] NORMAL: {normal_count} | ALERT_HIGH: {alert_count} | UART: {UART_LOG_PORT} | LED: {STATUS_LED_PIN}")
    return processed_rows


if __name__ == "__main__":
    in_file = sys.argv[1] if len(sys.argv) > 1 else "inputs/practice-data.csv"
    out_file = sys.argv[2] if len(sys.argv) > 2 else "outputs/working-output.csv"
    try:
        process_csv(in_file, out_file)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
