"""
Integration tests for the ValidationEngine and CLI.

These tests run the full pipeline — config → connector → engine → report —
to verify that all components work together correctly end-to-end.
"""

import json
import os
import sys
import tempfile

import pandas as pd
import pytest
import yaml

from src.data_validator.config_manager import ConfigurationManager
from src.data_validator.connectors.connectors import CSVConnector, InMemoryConnector
from src.data_validator.engine import ValidationEngine, generate_json_report
from src.data_validator.cli import main


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_csv_path(tmp_path):
    """Write a known messy CSV to a temp file and return the path."""
    csv_content = """user_id,name,email,score,status
1,Alice,alice@example.com,85.0,active
2,Bob,bob@example.com,92.0,inactive
2,Bob Dup,bob2@example.com,70.0,active
4,David,,250.0,UNKNOWN
5,Eve,eve@example.com,95.5,active
"""
    csv_file = tmp_path / "messy_data.csv"
    csv_file.write_text(csv_content)
    return str(csv_file)


@pytest.fixture
def sample_suite_path(tmp_path):
    """Write a comprehensive YAML suite to a temp file and return the path."""
    suite = {
        "dataset_name": "integration_test_dataset",
        "expectations": [
            {
                "expectation_type": "expect_table_row_count_to_be_between",
                "kwargs": {"min_value": 4, "max_value": 10}
            },
            {
                "expectation_type": "expect_column_to_not_be_null",
                "kwargs": {"column": "user_id"}
            },
            {
                "expectation_type": "expect_column_values_to_be_unique",
                "kwargs": {"column": "user_id"}
            },
            {
                "expectation_type": "expect_column_to_not_be_null",
                "kwargs": {"column": "email"}
            },
            {
                "expectation_type": "expect_column_values_to_be_of_type",
                "kwargs": {"column": "user_id", "type_": "int64"}
            },
            {
                "expectation_type": "expect_column_values_to_be_in_set",
                "kwargs": {"column": "status", "value_set": ["active", "inactive", "pending"]}
            },
            {
                "expectation_type": "expect_column_values_to_be_between",
                "kwargs": {"column": "score", "min_value": 0, "max_value": 100}
            },
            {
                "expectation_type": "expect_column_mean_to_be_between",
                "kwargs": {"column": "score", "min_value": 50.0, "max_value": 150.0}
            },
        ]
    }
    suite_file = tmp_path / "suite.yaml"
    suite_file.write_text(yaml.dump(suite))
    return str(suite_file)


@pytest.fixture
def passing_suite_path(tmp_path):
    """A suite that should fully PASS on a clean DataFrame."""
    suite = {
        "dataset_name": "clean_dataset",
        "expectations": [
            {
                "expectation_type": "expect_table_row_count_to_be_between",
                "kwargs": {"min_value": 1, "max_value": 100}
            },
            {
                "expectation_type": "expect_column_to_not_be_null",
                "kwargs": {"column": "id"}
            },
            {
                "expectation_type": "expect_column_values_to_be_unique",
                "kwargs": {"column": "id"}
            },
            {
                "expectation_type": "expect_column_mean_to_be_between",
                "kwargs": {"column": "value", "min_value": 0.0, "max_value": 100.0}
            },
        ]
    }
    suite_file = tmp_path / "passing_suite.yaml"
    suite_file.write_text(yaml.dump(suite))
    return str(suite_file)


@pytest.fixture
def clean_df():
    return pd.DataFrame({
        "id": [1, 2, 3, 4, 5],
        "name": ["Alice", "Bob", "Carol", "David", "Eve"],
        "value": [10.0, 20.0, 30.0, 40.0, 50.0],
    })


# ---------------------------------------------------------------------------
# ValidationEngine Integration Tests
# ---------------------------------------------------------------------------

class TestValidationEngineIntegration:

    def test_engine_runs_on_csv(self, sample_csv_path, sample_suite_path):
        config = ConfigurationManager(sample_suite_path)
        connector = CSVConnector(sample_csv_path)
        engine = ValidationEngine(config, connector)
        report = engine.run()

        assert "meta" in report
        assert "results" in report
        assert len(report["results"]) == len(config.expectations)

    def test_engine_detects_failures(self, sample_csv_path, sample_suite_path):
        """The messy CSV has duplicates, nulls, bad status, and out-of-range scores."""
        config = ConfigurationManager(sample_suite_path)
        connector = CSVConnector(sample_csv_path)
        engine = ValidationEngine(config, connector)
        report = engine.run()

        # Overall should fail because of the known issues
        assert report["meta"]["overall_success"] is False
        assert report["meta"]["failed_expectations"] > 0

    def test_engine_passes_on_clean_data(self, passing_suite_path, clean_df):
        config = ConfigurationManager(passing_suite_path)
        connector = InMemoryConnector(clean_df)
        engine = ValidationEngine(config, connector)
        report = engine.run()

        assert report["meta"]["overall_success"] is True
        assert all(r["success"] for r in report["results"])

    def test_engine_in_memory_connector(self, passing_suite_path, clean_df):
        config = ConfigurationManager(passing_suite_path)
        connector = InMemoryConnector(clean_df)
        engine = ValidationEngine(config, connector)
        report = engine.run()

        assert report["meta"]["dataset_name"] == "clean_dataset"
        assert len(report["results"]) == 4

    def test_engine_run_on_dataframe_method(self, passing_suite_path, clean_df):
        """Test the convenience run_on_dataframe() method."""
        config = ConfigurationManager(passing_suite_path)
        # Start with a CSV connector (even if we never use it)
        connector = InMemoryConnector(clean_df)
        engine = ValidationEngine(config, connector)

        # Use the convenience method with a different DataFrame
        report = engine.run_on_dataframe(clean_df)
        assert report["meta"]["overall_success"] is True

    def test_report_json_schema(self, sample_csv_path, sample_suite_path):
        """Verify the output conforms exactly to the JSON Report Schema Contract."""
        config = ConfigurationManager(sample_suite_path)
        connector = CSVConnector(sample_csv_path)
        engine = ValidationEngine(config, connector)
        report = engine.run()

        # Top-level keys
        assert set(report.keys()) == {"meta", "results"}

        # Meta keys
        meta = report["meta"]
        assert "timestamp" in meta
        assert "dataset_name" in meta
        assert "overall_success" in meta
        assert isinstance(meta["overall_success"], bool)
        assert meta["dataset_name"] == "integration_test_dataset"
        # ISO 8601 timestamp check
        assert "T" in meta["timestamp"]  # basic ISO format check

        # Results keys
        for result in report["results"]:
            assert "expectation_type" in result
            assert "kwargs" in result
            assert "success" in result
            assert "observed_value" in result
            assert isinstance(result["success"], bool)

    def test_fault_isolation_unknown_expectation(self, tmp_path, clean_df):
        """An unknown expectation_type should fail gracefully, not crash the engine."""
        suite = {
            "dataset_name": "fault_test",
            "expectations": [
                {
                    "expectation_type": "expect_column_to_not_be_null",
                    "kwargs": {"column": "id"}
                },
                {
                    "expectation_type": "expect_this_does_not_exist",
                    "kwargs": {}
                },
                {
                    "expectation_type": "expect_table_row_count_to_be_between",
                    "kwargs": {"min_value": 1, "max_value": 100}
                },
            ]
        }
        suite_file = tmp_path / "fault_suite.yaml"
        suite_file.write_text(yaml.dump(suite))

        config = ConfigurationManager(str(suite_file))
        engine = ValidationEngine(config, InMemoryConnector(clean_df))
        report = engine.run()

        # Should still generate 3 results (not crash)
        assert len(report["results"]) == 3

        # The first and third should pass, the second should fail
        assert report["results"][0]["success"] is True
        assert report["results"][1]["success"] is False
        assert "expectation_type" in report["results"][1]["observed_value"].lower() or \
               "not registered" in report["results"][1]["observed_value"].lower()
        assert report["results"][2]["success"] is True

    def test_generate_json_report_writes_file(self, tmp_path, sample_csv_path, sample_suite_path):
        config = ConfigurationManager(sample_suite_path)
        engine = ValidationEngine(config, CSVConnector(sample_csv_path))
        report = engine.run()

        output_path = str(tmp_path / "output_report.json")
        json_str = generate_json_report(report, output_path=output_path)

        # File should be written
        assert os.path.exists(output_path)

        # File should be valid JSON matching the report
        with open(output_path) as f:
            loaded = json.load(f)
        assert loaded["meta"]["dataset_name"] == report["meta"]["dataset_name"]

    def test_generate_json_report_without_file(self, clean_df, passing_suite_path):
        config = ConfigurationManager(passing_suite_path)
        engine = ValidationEngine(config, InMemoryConnector(clean_df))
        report = engine.run()

        json_str = generate_json_report(report)
        assert isinstance(json_str, str)
        parsed = json.loads(json_str)
        assert "meta" in parsed
        assert "results" in parsed


# ---------------------------------------------------------------------------
# CLI Integration Tests
# ---------------------------------------------------------------------------

class TestCLIIntegration:

    def test_cli_run_returns_0_on_passing_suite(self, tmp_path, passing_suite_path, clean_df):
        """CLI should exit 0 when all expectations pass."""
        csv_file = tmp_path / "clean.csv"
        clean_df.to_csv(str(csv_file), index=False)

        output_file = str(tmp_path / "report.json")
        exit_code = main([
            "run",
            "--config", passing_suite_path,
            "--data", str(csv_file),
            "--output", output_file,
        ])
        assert exit_code == 0
        assert os.path.exists(output_file)

        with open(output_file) as f:
            report = json.load(f)
        assert report["meta"]["overall_success"] is True

    def test_cli_run_returns_1_on_failing_suite(self, sample_csv_path, sample_suite_path, tmp_path):
        """CLI should exit 1 when any expectation fails."""
        output_file = str(tmp_path / "report.json")
        exit_code = main([
            "run",
            "--config", sample_suite_path,
            "--data", sample_csv_path,
            "--output", output_file,
        ])
        assert exit_code == 1

    def test_cli_run_returns_1_on_missing_data(self, passing_suite_path):
        """CLI should exit 1 gracefully when data file is not found."""
        exit_code = main([
            "run",
            "--config", passing_suite_path,
            "--data", "/nonexistent/data.csv",
        ])
        assert exit_code == 1

    def test_cli_run_returns_1_on_missing_config(self, tmp_path, clean_df):
        """CLI should exit 1 gracefully when config file is not found."""
        csv_file = tmp_path / "data.csv"
        clean_df.to_csv(str(csv_file), index=False)
        exit_code = main([
            "run",
            "--config", "/nonexistent/config.yaml",
            "--data", str(csv_file),
        ])
        assert exit_code == 1

    def test_cli_no_command_returns_1(self):
        """CLI with no subcommand should return 1 and show help."""
        exit_code = main([])
        assert exit_code == 1

    def test_cli_output_json_matches_schema(self, tmp_path, passing_suite_path, clean_df):
        """Output JSON from CLI must conform to the Report Schema Contract."""
        csv_file = tmp_path / "clean.csv"
        clean_df.to_csv(str(csv_file), index=False)
        output_file = str(tmp_path / "report.json")

        main([
            "run",
            "--config", passing_suite_path,
            "--data", str(csv_file),
            "--output", output_file,
        ])

        with open(output_file) as f:
            report = json.load(f)

        assert "meta" in report
        assert "results" in report
        assert "timestamp" in report["meta"]
        assert "dataset_name" in report["meta"]
        assert "overall_success" in report["meta"]

        for result in report["results"]:
            assert "expectation_type" in result
            assert "kwargs" in result
            assert "success" in result
            assert "observed_value" in result
