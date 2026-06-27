# Data Quality Validation Framework

A reusable, extensible data quality framework inspired by [Great Expectations](https://greatexpectations.io/). Define data quality rules declaratively in YAML/JSON, run validations against CSV files or in-memory DataFrames, and get structured JSON reports — all from a single CLI command or Python library call.

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Quick Start (Docker)](#quick-start-docker)
- [Local Setup](#local-setup)
- [CLI Reference](#cli-reference)
- [Configuration Schema](#configuration-schema)
- [Available Expectations](#available-expectations)
- [JSON Report Schema](#json-report-schema)
- [Library Usage (In-Memory)](#library-usage-in-memory)
- [Adding Custom Expectations](#adding-custom-expectations)
- [Running Tests](#running-tests)
- [Examples](#examples)

---

## Overview

Data quality issues — missing values, duplicates, out-of-range numbers, wrong types — silently corrupt analytics pipelines and ML models. This framework gives you **defensive data engineering**: catch issues before they propagate downstream.

**Key capabilities:**
- Declarative YAML/JSON configuration (no custom scripts per dataset)
- 7 built-in expectation types covering the most common data quality rules
- Fault-isolated execution (one bad check doesn't stop the rest)
- Structured JSON reports for CI/CD integration (Airflow, Jenkins, GitHub Actions)
- Use as a CLI tool or as a Python library mid-pipeline
- Fully containerized via Docker Compose

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        User Inputs                              │
│   YAML/JSON Config Suite      CSV File / In-Memory DataFrame    │
└────────────┬───────────────────────────┬────────────────────────┘
             │                           │
             ▼                           ▼
┌────────────────────┐      ┌─────────────────────────┐
│ Configuration      │      │  Data Connector          │
│ Manager            │      │  (Strategy Pattern)      │
│                    │      │                          │
│ Parses YAML/JSON   │      │  CSVConnector            │
│ Validates schema   │      │  InMemoryConnector       │
│ Returns config obj │      │  → pd.DataFrame          │
└────────────┬───────┘      └──────────────┬──────────┘
             │                             │
             └──────────────┬──────────────┘
                            ▼
             ┌──────────────────────────────┐
             │     Validation Engine        │
             │                              │
             │ 1. Loads DataFrame           │
             │ 2. Looks up expectations     │
             │    in registry               │
             │ 3. Executes with fault       │
             │    isolation                 │
             │ 4. Aggregates results        │
             └──────────────┬───────────────┘
                            │
             ┌──────────────┼───────────────┐
             ▼              ▼               ▼
      NotNull          Unique          TypeCheck
      Between          InSet           MeanBetween
      RowCount         ...             Custom
             │              │               │
             └──────────────┴───────────────┘
                            │
                            ▼
             ┌──────────────────────────────┐
             │     JSON Validation Report   │
             │   { meta, results[] }        │
             └──────────────────────────────┘
```

### Components

| Component | File | Responsibility |
|-----------|------|----------------|
| **ConfigurationManager** | `config_manager.py` | Parses YAML/JSON, validates schema |
| **CSVConnector** | `connectors/connectors.py` | Loads CSV → DataFrame, handles file errors |
| **InMemoryConnector** | `connectors/connectors.py` | Wraps existing DataFrame |
| **BaseExpectation** | `expectations/base.py` | Abstract contract all expectations implement |
| **Expectation classes** | `expectations/expectations.py` | 7 concrete validation rules |
| **EXPECTATION_REGISTRY** | `expectations/__init__.py` | String → class lookup table |
| **ValidationEngine** | `engine.py` | Orchestrates all components, fault isolation |
| **CLI** | `cli.py` | `argparse`-based entry point |

---

## Project Structure

```
data-quality-framework/
├── src/
│   └── data_validator/
│       ├── __init__.py
│       ├── __main__.py            # python -m src.data_validator
│       ├── cli.py                 # CLI entry point (argparse)
│       ├── config_manager.py      # YAML/JSON parser & schema validator
│       ├── engine.py              # ValidationEngine + report generator
│       ├── exceptions.py          # Custom exception hierarchy
│       ├── connectors/
│       │   ├── __init__.py
│       │   └── connectors.py      # CSVConnector, InMemoryConnector
│       └── expectations/
│           ├── __init__.py        # EXPECTATION_REGISTRY
│           ├── base.py            # BaseExpectation ABC
│           └── expectations.py    # 7 concrete expectation classes
├── tests/
│   ├── __init__.py
│   ├── test_expectations.py       # Unit tests for all 7 expectations
│   ├── test_connectors_config.py  # Unit tests for connectors & config
│   └── test_integration.py        # Full pipeline + CLI integration tests
├── examples/
│   ├── sample_data.csv            # 25-row messy dataset with known issues
│   ├── suite.yaml                 # Config exercising all 7 expectation types
│   └── output/
│       └── sample_validation_report.json   # Pre-generated sample report
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

---

## Quick Start (Docker)

> **Requirements:** Docker and Docker Compose installed.

```bash
# 1. Clone the repository
git clone https://github.com/your-username/data-quality-framework.git
cd data-quality-framework

# 2. Run the framework against the sample dataset
docker-compose up

# 3. View the generated report
cat output/validation_report.json
```

The container will:
- Read `examples/suite.yaml` (the expectation configuration)
- Validate `examples/sample_data.csv` against it
- Write the JSON report to `output/validation_report.json` on your host

**Expected output (summary):**
```
[FAILED] Dataset: users_table_extract | Passed: 8/13
```
This is correct — the sample dataset intentionally contains 5 data quality violations.

### Custom Validation via Docker

```bash
# Validate your own CSV with your own config
docker-compose run data-validator run \
  --config /app/examples/suite.yaml \
  --data /app/examples/sample_data.csv \
  --output /app/output/my_report.json \
  --verbose
```

---

## Local Setup

```bash
# 1. Create virtual environment
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set PYTHONPATH
export PYTHONPATH=$(pwd)       # Windows: set PYTHONPATH=%CD%

# 4. Run against sample data
python -m src.data_validator run \
  --config examples/suite.yaml \
  --data examples/sample_data.csv \
  --output output/report.json \
  --verbose
```

---

## CLI Reference

```
python -m src.data_validator run --config CONFIG --data DATA [--output OUTPUT] [--verbose]
```

| Argument | Required | Description |
|----------|----------|-------------|
| `--config` | ✅ | Path to YAML or JSON expectation suite |
| `--data` | ✅ | Path to the CSV data file |
| `--output` | ❌ | Path to write JSON report. If omitted, prints to stdout |
| `--verbose` | ❌ | Print progress info to stderr |

**Exit codes:**
- `0` — All expectations passed (`overall_success: true`)
- `1` — One or more failures, or a configuration/data loading error

**CI/CD usage:**
```bash
python -m src.data_validator run --config suite.yaml --data data.csv --output report.json
if [ $? -ne 0 ]; then
  echo "Data quality check failed. Halting pipeline."
  exit 1
fi
```

---

## Configuration Schema

```yaml
# Required: identifier for the dataset being validated
dataset_name: "my_dataset"

# Required: list of expectation blocks
expectations:
  - expectation_type: "expect_column_to_not_be_null"
    kwargs:
      column: "user_id"

  - expectation_type: "expect_table_row_count_to_be_between"
    kwargs:
      min_value: 1000
      max_value: 5000
```

Both YAML (`.yaml`, `.yml`) and JSON (`.json`) formats are supported.

---

## Available Expectations

### 1. `expect_column_to_not_be_null`
Ensure a column contains no missing values.
```yaml
- expectation_type: "expect_column_to_not_be_null"
  kwargs:
    column: "user_id"
```
- **Success:** Zero nulls found
- **Observed value:** Integer count of null values

---

### 2. `expect_column_values_to_be_unique`
Ensure all values in a column are unique (no duplicates).
```yaml
- expectation_type: "expect_column_values_to_be_unique"
  kwargs:
    column: "email"
```
- **Success:** Zero duplicate values
- **Observed value:** Integer count of duplicate rows

---

### 3. `expect_column_values_to_be_of_type`
Validate the Pandas dtype of a column.
```yaml
- expectation_type: "expect_column_values_to_be_of_type"
  kwargs:
    column: "score"
    type_: "float64"    # int64 | float64 | object | bool | datetime64[ns]
```
- **Success:** `str(df[column].dtype) == type_`
- **Observed value:** Actual dtype string (e.g., `"int64"`)

---

### 4. `expect_column_values_to_be_in_set`
Validate that all values belong to an allowed set (categorical validation).
```yaml
- expectation_type: "expect_column_values_to_be_in_set"
  kwargs:
    column: "status"
    value_set: ["active", "inactive", "pending"]
```
- **Success:** Zero values outside the set
- **Observed value:** `{"unexpected_count": N, "unexpected_values": [...]}`

---

### 5. `expect_column_values_to_be_between`
Ensure all non-null values fall within `[min_value, max_value]`.
```yaml
- expectation_type: "expect_column_values_to_be_between"
  kwargs:
    column: "age"
    min_value: 0
    max_value: 120
```
- **Success:** Zero rows outside the range
- **Observed value:** Integer count of out-of-range rows

---

### 6. `expect_column_mean_to_be_between`
Validate that the column's mean falls within an expected range.
```yaml
- expectation_type: "expect_column_mean_to_be_between"
  kwargs:
    column: "score"
    min_value: 60.0
    max_value: 95.0
```
- **Success:** `min_value <= mean <= max_value`
- **Observed value:** Calculated mean as a float

---

### 7. `expect_table_row_count_to_be_between`
Catch silent upstream failures by checking the table size.
```yaml
- expectation_type: "expect_table_row_count_to_be_between"
  kwargs:
    min_value: 10000
    max_value: 15000
```
- **Success:** `min_value <= len(df) <= max_value`
- **Observed value:** Total row count as an integer

---

## JSON Report Schema

```json
{
  "meta": {
    "timestamp": "2026-06-26T16:06:07.057130+00:00",
    "dataset_name": "users_table_extract",
    "overall_success": false,
    "total_expectations": 13,
    "passed_expectations": 8,
    "failed_expectations": 5
  },
  "results": [
    {
      "expectation_type": "expect_column_values_to_be_unique",
      "kwargs": { "column": "user_id" },
      "success": false,
      "observed_value": 1
    }
  ]
}
```

- `overall_success` is `true` **only if every single expectation passed**
- Timestamps are ISO 8601 UTC strings
- The report is machine-readable for downstream orchestrators

---

## Library Usage (In-Memory)

Use the framework mid-pipeline without touching the filesystem:

```python
import pandas as pd
from src.data_validator.config_manager import ConfigurationManager
from src.data_validator.connectors.connectors import InMemoryConnector
from src.data_validator.engine import ValidationEngine, generate_json_report

# Your existing DataFrame (e.g., after a transformation step)
df = pd.read_parquet("s3://my-bucket/data.parquet")

# Load the expectation suite
config = ConfigurationManager("suite.yaml")

# Validate in-memory
engine = ValidationEngine(config, InMemoryConnector(df))
report = engine.run()

# Or use the convenience method
report = engine.run_on_dataframe(df)

if not report["meta"]["overall_success"]:
    raise ValueError(f"Data quality failed: {generate_json_report(report)}")
```

---

## Adding Custom Expectations

1. **Create the class** — inherit from `BaseExpectation`, implement `validate()`:

```python
# src/data_validator/expectations/expectations.py (or a new file)
class ValidEmailExpectation(BaseExpectation):
    def validate(self, df) -> dict:
        column = self.kwargs.get("column")
        if not self._column_exists(df, column):
            return self._build_result(False, f"Column '{column}' not found.")

        import re
        pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
        invalid = ~df[column].dropna().str.match(pattern)
        invalid_count = int(invalid.sum())
        return self._build_result(invalid_count == 0, invalid_count)
```

2. **Register it** — add one line to `expectations/__init__.py`:

```python
from .expectations import ValidEmailExpectation

EXPECTATION_REGISTRY = {
    # ... existing entries ...
    "expect_column_values_to_be_valid_email": ValidEmailExpectation,
}
```

3. **Use it in config:**

```yaml
- expectation_type: "expect_column_values_to_be_valid_email"
  kwargs:
    column: "email"
```

That's it. The engine picks it up automatically.

---

## Running Tests

```bash
# Run all tests with verbose output
python -m pytest tests/ -v

# Run with coverage report
python -m pytest tests/ --cov=src --cov-report=term-missing

# Run only unit tests
python -m pytest tests/test_expectations.py tests/test_connectors_config.py -v

# Run only integration tests
python -m pytest tests/test_integration.py -v
```

**Test coverage:** 71 tests across unit and integration layers.

---

## Examples

See the `examples/` directory:

| File | Description |
|------|-------------|
| `sample_data.csv` | 25-row dataset with intentional quality issues |
| `suite.yaml` | 13-expectation config covering all 7 expectation types |
| `output/sample_validation_report.json` | Pre-generated report showing 5 failures |

**Known issues in `sample_data.csv` (intentional):**
- `user_id` = 2 appears twice (duplicate)
- `email` column has 3 null values
- `status` = `"UNKNOWN"` (not in allowed set)
- `score` = 250.0 (outside [0, 100] range)
- `age` = 150 (outside [0, 120] range)

