"""
Unit tests for Data Connectors and Configuration Manager.
"""

import json
import os
import tempfile

import pandas as pd
import pytest
import yaml

from src.data_validator.connectors.connectors import CSVConnector, InMemoryConnector
from src.data_validator.config_manager import ConfigurationManager
from src.data_validator.exceptions import DataValidationError, ConfigurationError


# ---------------------------------------------------------------------------
# CSVConnector Tests
# ---------------------------------------------------------------------------

class TestCSVConnector:

    @pytest.fixture
    def sample_csv(self, tmp_path):
        """Create a temporary CSV file for testing."""
        csv_file = tmp_path / "test_data.csv"
        csv_file.write_text("id,name,value\n1,Alice,10.5\n2,Bob,20.0\n3,Carol,30.5\n")
        return str(csv_file)

    def test_loads_csv_successfully(self, sample_csv):
        connector = CSVConnector(sample_csv)
        df = connector.get_dataframe()
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 3
        assert list(df.columns) == ["id", "name", "value"]

    def test_raises_on_missing_file(self):
        connector = CSVConnector("/nonexistent/path/data.csv")
        with pytest.raises(DataValidationError) as exc_info:
            connector.get_dataframe()
        assert "not found" in str(exc_info.value).lower()

    def test_raises_on_empty_csv(self, tmp_path):
        empty_file = tmp_path / "empty.csv"
        empty_file.write_text("")
        connector = CSVConnector(str(empty_file))
        with pytest.raises(DataValidationError) as exc_info:
            connector.get_dataframe()
        assert "empty" in str(exc_info.value).lower()

    def test_data_types_preserved(self, sample_csv):
        connector = CSVConnector(sample_csv)
        df = connector.get_dataframe()
        assert str(df["id"].dtype) == "int64"
        assert str(df["value"].dtype) == "float64"
        # Python 3.12+ uses 'str' dtype; earlier versions use 'object'
        assert str(df["name"].dtype) in ("object", "str")


# ---------------------------------------------------------------------------
# InMemoryConnector Tests
# ---------------------------------------------------------------------------

class TestInMemoryConnector:

    def test_returns_same_dataframe(self):
        df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
        connector = InMemoryConnector(df)
        result = connector.get_dataframe()
        pd.testing.assert_frame_equal(df, result)

    def test_raises_on_non_dataframe(self):
        with pytest.raises(DataValidationError) as exc_info:
            InMemoryConnector({"not": "a dataframe"})
        assert "pandas dataframe" in str(exc_info.value).lower()

    def test_raises_on_list_input(self):
        with pytest.raises(DataValidationError):
            InMemoryConnector([1, 2, 3])

    def test_raises_on_none_input(self):
        with pytest.raises(DataValidationError):
            InMemoryConnector(None)

    def test_accepts_empty_dataframe(self):
        df = pd.DataFrame()
        connector = InMemoryConnector(df)
        result = connector.get_dataframe()
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0


# ---------------------------------------------------------------------------
# ConfigurationManager Tests
# ---------------------------------------------------------------------------

class TestConfigurationManager:

    @pytest.fixture
    def valid_yaml_config(self, tmp_path):
        """Create a minimal valid YAML config file."""
        config = {
            "dataset_name": "test_dataset",
            "expectations": [
                {
                    "expectation_type": "expect_column_to_not_be_null",
                    "kwargs": {"column": "id"}
                }
            ]
        }
        config_file = tmp_path / "suite.yaml"
        config_file.write_text(yaml.dump(config))
        return str(config_file)

    @pytest.fixture
    def valid_json_config(self, tmp_path):
        """Create a minimal valid JSON config file."""
        config = {
            "dataset_name": "json_test_dataset",
            "expectations": [
                {
                    "expectation_type": "expect_table_row_count_to_be_between",
                    "kwargs": {"min_value": 1, "max_value": 100}
                }
            ]
        }
        config_file = tmp_path / "suite.json"
        config_file.write_text(json.dumps(config))
        return str(config_file)

    def test_parses_yaml_successfully(self, valid_yaml_config):
        manager = ConfigurationManager(valid_yaml_config)
        assert manager.dataset_name == "test_dataset"
        assert len(manager.expectations) == 1

    def test_parses_json_successfully(self, valid_json_config):
        manager = ConfigurationManager(valid_json_config)
        assert manager.dataset_name == "json_test_dataset"
        assert len(manager.expectations) == 1

    def test_raises_on_missing_file(self):
        with pytest.raises(ConfigurationError) as exc_info:
            ConfigurationManager("/no/such/file.yaml")
        assert "not found" in str(exc_info.value).lower()

    def test_raises_on_missing_dataset_name(self, tmp_path):
        config = {"expectations": [{"expectation_type": "x", "kwargs": {}}]}
        config_file = tmp_path / "bad.yaml"
        config_file.write_text(yaml.dump(config))
        with pytest.raises(ConfigurationError) as exc_info:
            ConfigurationManager(str(config_file))
        assert "dataset_name" in str(exc_info.value)

    def test_raises_on_missing_expectations(self, tmp_path):
        config = {"dataset_name": "test"}
        config_file = tmp_path / "bad.yaml"
        config_file.write_text(yaml.dump(config))
        with pytest.raises(ConfigurationError) as exc_info:
            ConfigurationManager(str(config_file))
        assert "expectations" in str(exc_info.value)

    def test_raises_on_empty_expectations(self, tmp_path):
        config = {"dataset_name": "test", "expectations": []}
        config_file = tmp_path / "bad.yaml"
        config_file.write_text(yaml.dump(config))
        with pytest.raises(ConfigurationError) as exc_info:
            ConfigurationManager(str(config_file))
        assert "empty" in str(exc_info.value).lower()

    def test_raises_on_missing_expectation_type(self, tmp_path):
        config = {
            "dataset_name": "test",
            "expectations": [{"kwargs": {"column": "id"}}]
        }
        config_file = tmp_path / "bad.yaml"
        config_file.write_text(yaml.dump(config))
        with pytest.raises(ConfigurationError):
            ConfigurationManager(str(config_file))

    def test_raises_on_missing_kwargs(self, tmp_path):
        config = {
            "dataset_name": "test",
            "expectations": [{"expectation_type": "expect_column_to_not_be_null"}]
        }
        config_file = tmp_path / "bad.yaml"
        config_file.write_text(yaml.dump(config))
        with pytest.raises(ConfigurationError):
            ConfigurationManager(str(config_file))

    def test_raises_on_unsupported_file_extension(self, tmp_path):
        config_file = tmp_path / "suite.txt"
        config_file.write_text("dataset_name: test\nexpectations: []\n")
        with pytest.raises(ConfigurationError) as exc_info:
            ConfigurationManager(str(config_file))
        assert "unsupported" in str(exc_info.value).lower()

    def test_raises_on_invalid_yaml_syntax(self, tmp_path):
        config_file = tmp_path / "bad.yaml"
        config_file.write_text("dataset_name: [invalid yaml: {{{")
        with pytest.raises(ConfigurationError):
            ConfigurationManager(str(config_file))

    def test_dataset_name_property(self, valid_yaml_config):
        manager = ConfigurationManager(valid_yaml_config)
        assert manager.dataset_name == "test_dataset"

    def test_expectations_property_returns_list(self, valid_yaml_config):
        manager = ConfigurationManager(valid_yaml_config)
        assert isinstance(manager.expectations, list)
        assert manager.expectations[0]["expectation_type"] == "expect_column_to_not_be_null"
