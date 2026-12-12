# Prototype Documentation: Simulated Sensor Monitor (SWYNEX Task 04)

## 1. Project Overview & Scope
This prototype implements a software-simulated embedded multi-channel sensor monitor designed for local sandbox execution without physical hardware deployment. It ingests strictly synthetic telemetry (`inputs/practice-data.csv`), maps each logical sensor channel (`voltage`, `current`, `temperature`) to a documented virtual microcontroller pinout, enforces input schema and physical transducer bounds, evaluates `value > threshold` conditions, and produces an auditable telemetry report (`outputs/working-output.csv`) alongside validation evidence (`validation-template.csv`).

---

## 2. Virtual Hardware Architecture & Wiring Specification
The prototype models an ESP32-class 32-bit microcontroller node operating in a deterministic offline simulation harness:

| Logical Sensor (`sensor`) | Virtual Interface / Bus | Microcontroller Pin Mapping | Signal Conditioning (Simulated) | Documented Practice Units | Valid Bounds Constraint |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `voltage` | `ADC1_CH0` (12-bit SAR ADC) | `GPIO36 (VP)` | 10:1 resistive voltage divider | `V` (synthetic practice units) | `0.0` to `120.0` |
| `current` | `ADC1_CH3` (12-bit SAR ADC) | `GPIO39 (VN)` | Hall-effect current shunt transducer | `A` (synthetic practice units) | `0.0` to `100.0` |
| `temperature` | `I2C0` Master Bus (400 kHz) | `GPIO21 (SDA)` / `GPIO22 (SCL)` @ `0x48` | Digital thermal sensor register read | `degC` (synthetic practice units) | `-40.0` to `125.0` |
| **Alert Indicator** | Digital GPIO Output | `GPIO2` (Active-High LED) | Driven `HIGH (ON)` when `value > threshold` | Logic Level (`HIGH` / `LOW`) | Binary state |
| **Host Telemetry** | `UART0` Serial Console | `GPIO1 (TX)` / `GPIO3 (RX)` @ `115200 bps` | Framing & summary status output | ASCII CSV / Log stream | UTF-8 |

### Virtual Block Diagram
```text
+-----------------------------------+       +----------------------------------------+
|  Synthetic Input Dataset          |       |  Simulated MCU Core (sensor_monitor_sim) |
|  (inputs/practice-data.csv)       | ----> |  1. Schema & Missing-Field Validator   |
|  - 24 records, 6 canonical fields |       |  2. Transducer Bounds Checker          |
+-----------------------------------+       |  3. Threshold Comparator (val > thresh)  |
                                            +-------------------+--------------------+
                                                                |
                         +--------------------------------------+--------------------------------------+
                         v                                      v                                      v
         +-------------------------------+      +-------------------------------+      +-------------------------------+
         | Virtual Peripherals           |      | Virtual Alert Output          |      | Working Output & Audit Logs   |
         | - ADC1_CH0 (GPIO36): voltage  |      | - GPIO2 LED: HIGH (ALERT_HIGH)|      | - outputs/working-output.csv  |
         | - ADC1_CH3 (GPIO39): current  |      |              LOW  (NORMAL)    |      | - validation-template.csv     |
         | - I2C0 0x48 (GPIO21/22): temp |      | - UART0 (115200 bps) summary  |      | - tests/validation-run.log    |
         +-------------------------------+      +-------------------------------+      +-------------------------------+
```

---

## 3. Input Data Dictionary & Original-to-Output Workflow
All original field names (`sample_id`, `timestamp`, `sensor`, `value`, `threshold`, `status`) from `practice-data.csv` and `data-dictionary.csv` are preserved verbatim without silent imputation.

### Workflow Steps
1. **Preserve Baseline Inputs:** Original supplied files (`practice-data.csv`, `data-dictionary.csv`, `mock-input.json`) are stored unmodified inside `inputs/`.
2. **Ingest & Validate Schema:** `sensor_monitor_sim.py` verifies file existence, non-zero size, required headers, and non-empty data rows. Any missing value raises an explicit error rather than inserting default numbers.
3. **Verify Constraints:** Timestamps are parsed against ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`), sensor names are checked against the three virtual channels, and numeric readings are validated against documented transducer bounds (`voltage`: `[0, 120]`, `current`: `[0, 100]`, `temperature`: `[-40, 125]`).
4. **Evaluate & Export:** Records passing validation are enriched with `virtual_interface`, `virtual_pin`, `delta` (`value - threshold`), `alert_state` (`ALERT_HIGH` if `value > threshold`, else `NORMAL`), and `gpio2_led` state, then written to `outputs/working-output.csv`.

---

## 4. Documented Assumptions & Design Decisions

### Assumptions
* **Synthetic Practice Scale:** Per `data-dictionary.csv`, numeric `value` and `threshold` entries represent fictional practice values; units (`V`, `A`, `degC`) are assigned per sensor domain for realistic embedded interface modeling.
* **Strict Breach Inequality:** An alert condition (`ALERT_HIGH`) triggers strictly when `value > threshold`; readings equal to or below `threshold` remain `NORMAL`.
* **Workflow Status Independence:** The input `status` field (`open`, `pending`, `closed`) tracks ticket/lifecycle state from upstream processing and is validated against allowed enum values without altering hardware threshold evaluation.
* **Offline Sandbox Isolation:** Execution occurs strictly in a local Python 3 environment with zero network calls, external APIs, or real hardware drivers.

### Engineering Decisions
* **Fail-Fast Validation Over Silent Replacement:** In safety-critical embedded telemetry, silently replacing missing or out-of-range readings with `0` or mean values masks sensor faults. The prototype halts immediately with row-level diagnostics.
* **Deterministic Reproducibility:** Standard library Python (`csv`, `json`, `datetime`) was chosen so any reviewer can reproduce identical outputs with zero third-party package dependencies.
* **Traceable Pin Enrichment:** Including `virtual_interface` and `virtual_pin` columns in `working-output.csv` directly links each logical telemetry row to its simulated hardware bus.

---

## 5. Limitations Without Physical Deployment
1. **No Electrical Noise, Quantization Error, or Drift:** Simulated readings are exact numeric values from CSV rather than raw 12-bit ADC counts (`0–4095`) subject to reference voltage ripple, thermal drift, or EMI.
2. **No Bus Timing or Protocol Contention:** Virtual I2C (`0x48`) and UART0 (`115200 bps`) interfaces do not model clock stretching, NACK retries, bus capacitance, or interrupt latency.
3. **Discrete File-Based Execution:** The prototype processes a 24-record batch (`2026-01-01T08:00:00Z` to `2026-01-02T07:00:00Z`) rather than executing continuous hardware timer ISRs or RTOS tasks.
4. **Absence of Physical Actuation & Power Metrics:** `GPIO2` LED state changes are logged textually; physical current draw, brown-out resets, and watchdog timer recoveries are not simulated.

---

## 6. How to Reproduce
Run the following commands from the `prototype_submission/` directory using Python 3.8+:

```bash
# 1. Execute normal baseline workflow (T01)
python3 sensor_monitor_sim.py inputs/practice-data.csv outputs/working-output.csv

# 2. Execute empty-input validation test (T02 - expects exit code 1)
python3 sensor_monitor_sim.py tests/synthetic-empty-input.csv outputs/t02-out.csv

# 3. Execute constraint-violation validation test (T03 - expects exit code 1)
python3 sensor_monitor_sim.py tests/synthetic-constraint-violation.csv outputs/t03-out.csv
```
