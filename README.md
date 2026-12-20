# GridGuard ⚡
### Autonomous Winter Electrical Overload & Grid-Safety Autopilot

<!-- ========================================================= -->
<!-- IMPORTANT LINKS: Replace these placeholders before publishing -->
<!-- ========================================================= -->

| Resource | URL |
|---|---|
| **GitHub Repository** | `[ADD_GITHUB_REPOSITORY_URL]` |
| **Live Dashboard (AWS Amplify)** | https://index-mrrz71.amplify.app/ |
| **API Gateway Endpoint** |  https://g81o6z4l9k.execute-api.ap-south-1.amazonaws.com |
| **Demo Video** | `[ADD_DEMO_VIDEO_URL]` |
| **Project Documentation** | https://docs.google.com/document/d/1N17zTTzrQfrYPc6EzytygHPy_p6hNQ463_p7B9Y0Jg8/edit?usp=sharing |

---

## 1. Overview

GridGuard is an AI-powered, safety-first electrical load monitoring and overload-prevention system designed for Indian winter residential circuits, hostels, apartments, and small offices.

During winter, simultaneous operation of high-power appliances such as room heaters, storage geysers, and EV chargers can push a sanctioned 5 kW electrical circuit beyond its safe operating range. This can cause Miniature Circuit Breaker (MCB) trips and voltage instability.

GridGuard aims to detect these conditions before they escalate and recommend safe, reversible load-shedding actions.

Rather than allowing an AI agent to arbitrarily control electrical devices, GridGuard uses a **constrained remediation architecture** combining machine learning, strict action allowlists, dry-run simulations, and human approval.

### Key Features

- **Predictive Anomaly Detection:** Uses an offline-trained Isolation Forest model to identify unusual electrical load patterns.
- **Multi-Device Monitoring:** Tracks simulated wattage and voltage readings from four appliances.
- **Explainable Alerts:** Uses feature-level z-scores to explain why an anomaly was detected.
- **Safe Remediation:** Only predefined, reversible actions can be proposed.
- **Dry-Run Simulation:** Estimates the wattage reduction before recommending an action.
- **Human-in-the-Loop Approval:** Operators can approve an action once or save a rule for future matching incidents.
- **Policy-Based Autonomy:** Previously approved rules can trigger automatic simulated remediation.
- **AWS Serverless Architecture:** Uses AWS Lambda, API Gateway, DynamoDB, and SNS.

---

## 2. System Architecture

GridGuard follows a four-layer, event-driven architecture.

```mermaid
flowchart TB
    subgraph L1["1. Presentation & Intake Layer"]
        SIM["Python Telemetry Simulator"]
        UI["AWS Amplify Dashboard"]
    end

    subgraph L2["2. API & Security Layer"]
        API["Amazon API Gateway<br/>HTTP API"]
    end

    subgraph L3["3. Compute, ML & Control Plane"]
        INGEST["Lambda: ingest-detect"]
        ML["Isolation Forest<br/>Feature Engineering<br/>Z-score Explanation"]
        TRIAGE["Lambda: triage-remediate"]
        DRY["Dry-Run Safety Check"]
        POLICY["Allowlist & Approval Policy"]
    end

    subgraph L4["4. Storage & Notifications"]
        TELE["DynamoDB<br/>gridguard_telemetry"]
        INCIDENT["DynamoDB<br/>gridguard_incidents"]
        RULES["DynamoDB<br/>gridguard_rules"]
        SNS["Amazon SNS<br/>Operator Alerts"]
    end

    SIM -->|"POST /telemetry"| API
    UI <-->|"Dashboard API requests"| API
    API --> INGEST
    INGEST --> ML
    ML --> TELE
    ML -->|"Anomaly detected"| TRIAGE
    TRIAGE --> DRY
    DRY --> POLICY
    POLICY --> RULES
    TRIAGE --> INCIDENT
    TRIAGE --> SNS
    SNS --> UI
```

### Architecture Components

| Component | Responsibility |
|---|---|
| Python Simulator | Generates normal, overload, and voltage-sag telemetry |
| Amazon API Gateway | Exposes HTTP endpoints for telemetry and dashboard operations |
| `gridguard-ingest-detect` | Validates telemetry, engineers features, runs anomaly detection |
| `gridguard-triage-remediate` | Evaluates safe remediation actions and approval policies |
| Amazon DynamoDB | Stores telemetry, incidents, and approved rules |
| Amazon SNS | Sends operator notifications |
| AWS Amplify | Hosts the web dashboard |

---

## 3. End-to-End Workflow

```mermaid
flowchart TD
    A["Simulated appliance telemetry"] --> B["API Gateway"]
    B --> C["Ingest & Detect Lambda"]
    C --> D["Feature Engineering"]
    D --> E["Isolation Forest Inference"]

    E --> F{"Anomaly detected?"}

    F -->|"No"| G["Store telemetry"]
    G --> H["Return success"]

    F -->|"Yes"| I["Invoke Triage Lambda"]
    I --> J["Validate action against strict allowlist"]
    J --> K{"Action permitted?"}

    K -->|"No"| X["Reject remediation"]
    K -->|"Yes"| L["Dry-run wattage calculation"]

    L --> M{"Post-action load below safety threshold?"}
    M -->|"No"| X
    M -->|"Yes"| N["Check DynamoDB approval rule"]

    N --> O{"Previously approved?"}

    O -->|"No"| P["Create PENDING incident"]
    P --> Q["Send SNS notification"]
    Q --> R["Operator reviews action"]

    R --> S{"Approval decision"}
    S -->|"Approve Once"| T["Approve current incident"]
    S -->|"Always Allow"| U["Save auto-approval policy"]

    O -->|"Yes"| V["AUTO_EXECUTED status<br/>Simulated remediation"]

    T --> W["Record incident"]
    U --> W
    V --> W
```

### Example Scenario

A simulated circuit experiences a combined load of 6,500 W against a sanctioned 5,000 W limit.

GridGuard:

1. Receives the four-device telemetry snapshot.
2. Calculates circuit-level features.
3. Detects an abnormal load pattern.
4. Selects a permitted remediation action.
5. Runs a dry-run calculation.
6. Estimates the circuit load after the proposed action.
7. Requests operator approval if no matching approved rule exists.
8. Records the incident and sends an alert.

**Illustrative dry-run:**

| Parameter | Value |
|---|---:|
| Initial circuit load | 6,500 W |
| Sanctioned circuit limit | 5,000 W |
| Proposed action | Pause geyser for 12 minutes |
| Estimated load reduction | 2,000 W |
| Predicted post-action load | 4,500 W |

The calculation is a simulation, not a measurement of actual electrical switching.

---

## 4. Machine Learning & Explainability

GridGuard uses an offline-trained **Isolation Forest** model implemented with scikit-learn.

The model is designed to detect unusual combinations of appliance loads and electrical conditions without requiring GPU infrastructure.

### ML Pipeline

```mermaid
flowchart TD
    A["Generate normal baseline telemetry"] --> B["Create feature dataset"]
    B --> C["Train Isolation Forest"]
    C --> D["Export iforest.joblib"]
    B --> E["Calculate baseline statistics"]
    E --> F["Export baseline_stats.json"]

    D --> G["AWS Lambda Deployment Package"]
    F --> G

    G --> H["Real-time Feature Extraction"]
    H --> I["Isolation Forest Inference"]
    I --> J["Feature Z-score Analysis"]
    J --> K["Explainable Incident Output"]
```

### Features Used

| Feature | Description | Purpose |
|---|---|---|
| `total_circuit_watts` | Sum of wattage across all four devices | Detects proximity to the 5 kW circuit limit |
| `watts_delta_30s` | Change in circuit wattage over 30 seconds | Identifies sudden load increases |
| `active_high_load_count` | Number of devices drawing over 1,000 W | Detects simultaneous high-power usage |
| `voltage_deviation` | Absolute deviation from nominal 230 V | Identifies abnormal voltage conditions |
| `hour_sin` / `hour_cos` | Cyclical encoding of hour of day | Captures time-dependent usage patterns |

### Explainability

GridGuard calculates feature-level z-scores using the training baseline's mean and standard deviation.

The two strongest contributing features are included in the incident explanation.

Example:

> Circuit load reached 6,500 W, significantly above its normal operating baseline. Multiple high-power appliances were active simultaneously.

This makes alerts easier to interpret than an unexplained anomaly score.

### Model Artifacts

```text
ml/
├── iforest.joblib
├── baseline_stats.json
└── train_model.py
```

---

## 5. Safe Remediation & Control Plane

A central design principle of GridGuard is that **machine learning detects anomalies, but it does not independently authorize electrical control actions.**

All remediation proposals must pass server-side validation.

### Strict Action Allowlist

| Action ID | Device | Estimated Reduction | Maximum Duration |
|---|---|---:|---:|
| `PAUSE_EV_15M` | EV charger | 1,800 W | 15 min |
| `PAUSE_GEYSER_12M` | Storage geyser | 2,000 W | 12 min |
| `ECO_HEATER_R2` | Room heater 2 | 600 W | 20 min |

Each action is predefined, reversible, and subject to a dry-run safety check.

### Approval Modes

**Approve Once**

- Authorizes the current proposed action.
- Does not create a persistent auto-approval rule.

**Always Allow This Rule**

- Saves an explicit operator-approved policy.
- Allows future matching incidents to use the approved action automatically, subject to safety checks.

**Automatic Execution**

- Only applies to an existing approved rule.
- Still requires allowlist validation and a successful dry-run.
- Records the incident status.

---

## 6. AWS Infrastructure

GridGuard uses AWS managed services to support an event-driven, serverless implementation.

| AWS Service | Usage |
|---|---|
| AWS Lambda | Serverless telemetry processing and remediation logic |
| Amazon API Gateway | HTTP API endpoints |
| Amazon DynamoDB | Telemetry, incident, and policy storage |
| Amazon SNS | Operator notifications |
| AWS Amplify | Dashboard hosting |
| Amazon CloudWatch | Lambda execution logs and monitoring |
| AWS IAM | Least-privilege execution permissions |

### DynamoDB Data Model

Three DynamoDB tables are used.

**1. `gridguard_telemetry`**

Stores time-series telemetry for individual devices.

| Attribute | Type | Description |
|---|---|---|
| `device_id` | String (PK) | Appliance identifier |
| `ts` | Number (SK) | Timestamp in milliseconds |
| `watts` | Number | Instantaneous wattage |
| `voltage` | Number | Observed voltage |
| `temp_c` | Number | Appliance temperature |
| `is_anomaly` | Boolean | Anomaly flag |
| `anomaly_score` | Number | Model anomaly score |

**2. `gridguard_incidents`**

Stores detected incidents and remediation information.

| Attribute | Type | Description |
|---|---|---|
| `incident_id` | String (PK) | Unique incident identifier |
| `ts` | Number | Incident timestamp |
| `status` | String | PENDING, APPROVED, or AUTO_EXECUTED |
| `total_watts` | Number | Current circuit load |
| `limit_watts` | Number | Circuit limit |
| `proposed_action` | String | Allowlisted action |
| `dry_run_delta_w` | Number | Estimated wattage change |
| `explanation` | String | Human-readable anomaly explanation |

**3. `gridguard_rules`**

Stores operator-approved remediation policies.

| Attribute | Type | Description |
|---|---|---|
| `action_id` | String (PK) | Remediation action identifier |
| `rule_id` | String | Policy identifier |
| `condition` | String | Rule condition |
| `auto_approve` | Boolean | Whether future matching actions are approved |
| `approved_count` | Number | Number of approvals |

---

## 7. API Structure

The following routes describe the intended application interface. Confirm the deployed route integrations and authorization settings against the AWS API Gateway configuration before using the endpoint URLs.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/telemetry` | Submit telemetry snapshots |
| GET | `/telemetry` | Retrieve telemetry for the dashboard |
| GET | `/incidents` | Retrieve detected incidents |
| POST | `/incidents/approve` | Approve an incident or save an approval rule |

### Example Telemetry Request

```json
{
  "ts": 1797667200000,
  "voltage": 218,
  "devices": [
    {
      "device_id": "geyser_bath",
      "watts": 2000,
      "temp_c": 45
    },
    {
      "device_id": "heater_room1",
      "watts": 1500,
      "temp_c": 30
    },
    {
      "device_id": "heater_room2",
      "watts": 1200,
      "temp_c": 29
    },
    {
      "device_id": "ev_charger",
      "watts": 1800,
      "temp_c": 32
    }
  ]
}
```

The ingest Lambda calculates total circuit wattage from the individual device readings.

---

## 8. Project Structure

The following is the intended repository organization. Adjust filenames to match the final implementation.

```text
GridGuard/
│
├── simulator/
│   ├── sim.py
│   └── normal_baseline.csv
│
├── ml/
│   ├── train_model.py
│   ├── iforest.joblib
│   └── baseline_stats.json
│
├── lambda/
│   ├── ingest_detect/
│   │   └── lambda_function.py
│   │
│   └── triage_remediate/
│       └── lambda_function.py
│
├── dashboard/
│   ├── src/
│   ├── public/
│   └── package.json
│
├── docs/
│   └── architecture.md
│
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 9. Local Setup & Execution

### Prerequisites

- Python 3.11
- AWS account
- AWS CLI
- Configured AWS IAM credentials for deployment or testing
- Node.js and npm, if running the dashboard locally

### Clone the Repository

```bash
git clone [ADD_GITHUB_REPOSITORY_URL]
cd GridGuard
```

### Create a Python Virtual Environment

**Windows:**

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
```

**Linux / macOS:**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Configure Environment Variables

Create a local `.env` file:

```env
AWS_REGION=ap-south-1
SNS_TOPIC_ARN=[YOUR_SNS_TOPIC_ARN]
```

Never commit `.env`, AWS access keys, or other secrets to GitHub.

Lambda functions should use IAM execution roles for AWS service access.

### Run the Telemetry Simulator

The simulator is intended to support three operating modes:

```bash
python simulator/sim.py --mode normal
```

```bash
python simulator/sim.py --mode overload_spike
```

```bash
python simulator/sim.py --mode voltage_sag
```

- `normal`: Generates normal appliance usage.
- `overload_spike`: Simulates simultaneous high-power appliance usage.
- `voltage_sag`: Simulates abnormal voltage conditions.

---

## 10. Security Considerations

GridGuard follows a safety-first security model.

| Threat | Mitigation |
|---|---|
| Spoofed telemetry requests | API authentication or shared HMAC validation |
| Unsafe model-generated actions | Immutable server-side action allowlist |
| Incorrect remediation | Mandatory dry-run wattage validation |
| Unauthorized policy changes | Authenticated approval endpoints |
| Credential exposure | IAM roles and environment-based configuration |
| Excessive API traffic | API Gateway throttling |
| Excessive Lambda permissions | Least-privilege IAM policies |
| Untraceable remediation | Timestamped incident records |

### Important Safety Boundaries

- No arbitrary model-generated device commands are accepted.
- No unlisted action can be executed.
- No remediation proceeds without a successful dry-run.
- Approval decisions must be validated server-side.
- AWS credentials must never be embedded in frontend code.
- The MVP does not connect to physical electrical relays or perform live mains-voltage switching.

**GridGuard is a simulation-based prototype, not a certified electrical protection system.** Real-world deployment would require appropriate electrical engineering validation, certified hardware, fail-safe mechanisms, and regulatory compliance.

---

## 11. Demo Scenario

The demonstration is designed to show the complete anomaly-detection and approval workflow.

| Stage | Demonstration |
|---|---|
| Normal operation | Run the simulator in normal mode and display live circuit load |
| Overload detection | Trigger a 6,500 W simulated circuit load |
| ML detection | Show the Isolation Forest anomaly result |
| Explainability | Display the leading feature-level explanations |
| Dry-run | Show the predicted reduction from 6,500 W to 4,500 W |
| Human approval | Approve the proposed remediation |
| Policy learning | Save the rule using Always Allow |
| Closed-loop test | Trigger the same pattern again and demonstrate policy-backed automatic simulated remediation |

---

## 12. Future Scope

Potential extensions beyond the hackathon MVP include:

- Integration with certified smart energy meters.
- Real-time appliance-level power monitoring.
- More advanced load forecasting.
- User-defined scheduling and appliance priorities.
- Integration with building energy management systems.
- Multi-circuit monitoring for apartments and hostels.
- Improved audit-event history and policy versioning.
- Stronger authentication and device identity management.

---

## 13. Technology Stack

**Machine Learning**
- Python
- Scikit-learn
- Isolation Forest
- NumPy
- Pandas
- Joblib

**Cloud & Backend**
- AWS Lambda
- Amazon API Gateway
- Amazon DynamoDB
- Amazon SNS
- AWS IAM
- Amazon CloudWatch

**Frontend**
- React / HTML / CSS
- Chart.js
- AWS Amplify

---

## 14. Project Information

**Project:** GridGuard – Autonomous Winter Electrical Overload & Grid-Safety Autopilot

**Domain:** Applied Machine Learning, Cloud Architecture, Event-Driven Systems, Control-Plane Safety

**Cloud Platform:** Amazon Web Services

**Region:** Asia Pacific (Mumbai), `ap-south-1`

**Model:** Isolation Forest

**Circuit Reference:** 5 kW single-phase electrical circuit

**Project Type:** Hackathon MVP / Simulation-Based Prototype

---

### Built with a focus on explainable AI, constrained autonomy, and electrical safety.
