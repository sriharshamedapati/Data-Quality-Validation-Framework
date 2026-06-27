"""
Unit tests for all Expectation classes.

Each test class focuses on a single expectation, verifying:
  - Success case (data meets the expectation)
  - Failure case (data violates the expectation)
  - Edge cases (missing columns, empty DataFrames, wrong types)
"""

import pytest
import pandas as pd
import numpy as np

from src.data_validator.expectations.expectations import (
    NotNullExpectation,
    UniqueExpectation,
    TypeExpectation,
    InSetExpectation,
    BetweenExpectation,
    MeanBetweenExpectation,
    RowCountBetweenExpectation,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def clean_df():
    """A clean, well-formed DataFrame for success-case tests."""
    return pd.DataFrame({
        "user_id": [1, 2, 3, 4, 5],
        "name": ["Alice", "Bob", "Carol", "David", "Eve"],
        "score": [85.0, 92.0, 61.5, 78.0, 95.5],
        "status": ["active", "inactive", "active", "pending", "active"],
        "age": [25, 30, 22, 45, 28],
    })


@pytest.fixture
def dirty_df():
    """A DataFrame with known data quality issues for failure-case tests."""
    return pd.DataFrame({
        "user_id": [1, 2, 2, 4, 5],          # duplicate: 2 appears twice
        "name": ["Alice", "Bob", None, "David", None],  # 2 nulls
        "score": [85.0, 92.0, 61.5, 250.0, 95.5],      # 250.0 is out of range
        "status": ["active", "inactive", "UNKNOWN", "pending", "active"],  # bad value
        "age": [25, 30, 22, 150, 28],          # 150 is out of range
    })


# ---------------------------------------------------------------------------
# NotNullExpectation
# ---------------------------------------------------------------------------

class TestNotNullExpectation:

    def test_success_no_nulls(self, clean_df):
        exp = NotNullExpectation("expect_column_to_not_be_null", {"column": "user_id"})
        result = exp.validate(clean_df)
        assert result["success"] is True
        assert result["observed_value"] == 0
        assert result["expectation_type"] == "expect_column_to_not_be_null"

    def test_failure_has_nulls(self, dirty_df):
        exp = NotNullExpectation("expect_column_to_not_be_null", {"column": "name"})
        result = exp.validate(dirty_df)
        assert result["success"] is False
        assert result["observed_value"] == 2  # exactly 2 nulls in dirty_df name column

    def test_column_not_found(self, clean_df):
        exp = NotNullExpectation("expect_column_to_not_be_null", {"column": "nonexistent"})
        result = exp.validate(clean_df)
        assert result["success"] is False
        assert "not found" in result["observed_value"].lower()

    def test_all_nulls(self):
        df = pd.DataFrame({"col": [None, None, None]})
        exp = NotNullExpectation("expect_column_to_not_be_null", {"column": "col"})
        result = exp.validate(df)
        assert result["success"] is False
        assert result["observed_value"] == 3

    def test_returns_required_keys(self, clean_df):
        exp = NotNullExpectation("expect_column_to_not_be_null", {"column": "user_id"})
        result = exp.validate(clean_df)
        assert "success" in result
        assert "expectation_type" in result
        assert "kwargs" in result
        assert "observed_value" in result


# ---------------------------------------------------------------------------
# UniqueExpectation
# ---------------------------------------------------------------------------

class TestUniqueExpectation:

    def test_success_all_unique(self, clean_df):
        exp = UniqueExpectation("expect_column_values_to_be_unique", {"column": "user_id"})
        result = exp.validate(clean_df)
        assert result["success"] is True
        assert result["observed_value"] == 0

    def test_failure_has_duplicates(self, dirty_df):
        exp = UniqueExpectation("expect_column_values_to_be_unique", {"column": "user_id"})
        result = exp.validate(dirty_df)
        assert result["success"] is False
        assert result["observed_value"] == 1  # 1 duplicate (user_id=2 appears twice)

    def test_column_not_found(self, clean_df):
        exp = UniqueExpectation("expect_column_values_to_be_unique", {"column": "ghost"})
        result = exp.validate(clean_df)
        assert result["success"] is False

    def test_empty_column(self):
        df = pd.DataFrame({"col": pd.Series([], dtype="float64")})
        exp = UniqueExpectation("expect_column_values_to_be_unique", {"column": "col"})
        result = exp.validate(df)
        assert result["success"] is True
        assert result["observed_value"] == 0

    def test_multiple_duplicates(self):
        df = pd.DataFrame({"col": [1, 1, 1, 2, 2, 3]})
        exp = UniqueExpectation("expect_column_values_to_be_unique", {"column": "col"})
        result = exp.validate(df)
        assert result["success"] is False
        assert result["observed_value"] == 3  # 3 duplicates (6 total - 3 unique)


# ---------------------------------------------------------------------------
# TypeExpectation
# ---------------------------------------------------------------------------

class TestTypeExpectation:

    def test_success_correct_int64(self, clean_df):
        exp = TypeExpectation(
            "expect_column_values_to_be_of_type",
            {"column": "user_id", "type_": "int64"}
        )
        result = exp.validate(clean_df)
        assert result["success"] is True
        assert result["observed_value"] == "int64"

    def test_success_correct_float64(self, clean_df):
        exp = TypeExpectation(
            "expect_column_values_to_be_of_type",
            {"column": "score", "type_": "float64"}
        )
        result = exp.validate(clean_df)
        assert result["success"] is True

    def test_success_correct_object(self, clean_df):
        # Python 3.12+ may report string columns as 'str' instead of 'object'
        actual_dtype = str(clean_df["name"].dtype)
        exp = TypeExpectation(
            "expect_column_values_to_be_of_type",
            {"column": "name", "type_": actual_dtype}
        )
        result = exp.validate(clean_df)
        assert result["success"] is True
        assert result["observed_value"] == actual_dtype

    def test_failure_wrong_type(self, clean_df):
        exp = TypeExpectation(
            "expect_column_values_to_be_of_type",
            {"column": "user_id", "type_": "float64"}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False
        assert result["observed_value"] == "int64"  # actual dtype returned

    def test_column_not_found(self, clean_df):
        exp = TypeExpectation(
            "expect_column_values_to_be_of_type",
            {"column": "missing", "type_": "int64"}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False


# ---------------------------------------------------------------------------
# InSetExpectation
# ---------------------------------------------------------------------------

class TestInSetExpectation:

    def test_success_all_in_set(self, clean_df):
        exp = InSetExpectation(
            "expect_column_values_to_be_in_set",
            {"column": "status", "value_set": ["active", "inactive", "pending"]}
        )
        result = exp.validate(clean_df)
        assert result["success"] is True
        assert result["observed_value"]["unexpected_count"] == 0

    def test_failure_has_unexpected_values(self, dirty_df):
        exp = InSetExpectation(
            "expect_column_values_to_be_in_set",
            {"column": "status", "value_set": ["active", "inactive", "pending"]}
        )
        result = exp.validate(dirty_df)
        assert result["success"] is False
        assert result["observed_value"]["unexpected_count"] == 1
        assert "UNKNOWN" in result["observed_value"]["unexpected_values"]

    def test_column_not_found(self, clean_df):
        exp = InSetExpectation(
            "expect_column_values_to_be_in_set",
            {"column": "missing", "value_set": ["a", "b"]}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False

    def test_empty_value_set(self, clean_df):
        exp = InSetExpectation(
            "expect_column_values_to_be_in_set",
            {"column": "status", "value_set": []}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False  # nothing is in an empty set
        assert result["observed_value"]["unexpected_count"] == 5


# ---------------------------------------------------------------------------
# BetweenExpectation
# ---------------------------------------------------------------------------

class TestBetweenExpectation:

    def test_success_all_in_range(self, clean_df):
        exp = BetweenExpectation(
            "expect_column_values_to_be_between",
            {"column": "score", "min_value": 0, "max_value": 100}
        )
        result = exp.validate(clean_df)
        assert result["success"] is True
        assert result["observed_value"] == 0

    def test_failure_values_out_of_range(self, dirty_df):
        exp = BetweenExpectation(
            "expect_column_values_to_be_between",
            {"column": "score", "min_value": 0, "max_value": 100}
        )
        result = exp.validate(dirty_df)
        assert result["success"] is False
        assert result["observed_value"] == 1  # score=250.0

    def test_failure_age_out_of_range(self, dirty_df):
        exp = BetweenExpectation(
            "expect_column_values_to_be_between",
            {"column": "age", "min_value": 0, "max_value": 120}
        )
        result = exp.validate(dirty_df)
        assert result["success"] is False
        assert result["observed_value"] == 1  # age=150

    def test_column_not_found(self, clean_df):
        exp = BetweenExpectation(
            "expect_column_values_to_be_between",
            {"column": "ghost", "min_value": 0, "max_value": 100}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False

    def test_inclusive_boundary_values(self):
        df = pd.DataFrame({"val": [0, 50, 100]})
        exp = BetweenExpectation(
            "expect_column_values_to_be_between",
            {"column": "val", "min_value": 0, "max_value": 100}
        )
        result = exp.validate(df)
        assert result["success"] is True

    def test_handles_nulls_gracefully(self):
        df = pd.DataFrame({"val": [1.0, None, 99.0]})
        exp = BetweenExpectation(
            "expect_column_values_to_be_between",
            {"column": "val", "min_value": 0, "max_value": 100}
        )
        result = exp.validate(df)
        assert result["success"] is True  # nulls are excluded from range check


# ---------------------------------------------------------------------------
# MeanBetweenExpectation
# ---------------------------------------------------------------------------

class TestMeanBetweenExpectation:

    def test_success_mean_in_range(self, clean_df):
        # scores: 85.0, 92.0, 61.5, 78.0, 95.5 → mean = 82.4
        exp = MeanBetweenExpectation(
            "expect_column_mean_to_be_between",
            {"column": "score", "min_value": 70.0, "max_value": 95.0}
        )
        result = exp.validate(clean_df)
        assert result["success"] is True
        assert abs(result["observed_value"] - 82.4) < 0.01

    def test_failure_mean_out_of_range(self, clean_df):
        exp = MeanBetweenExpectation(
            "expect_column_mean_to_be_between",
            {"column": "score", "min_value": 90.0, "max_value": 100.0}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False

    def test_failure_non_numeric_column(self, clean_df):
        exp = MeanBetweenExpectation(
            "expect_column_mean_to_be_between",
            {"column": "name", "min_value": 0.0, "max_value": 100.0}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False
        # Should contain an error message, not crash
        assert isinstance(result["observed_value"], (str, float))

    def test_column_not_found(self, clean_df):
        exp = MeanBetweenExpectation(
            "expect_column_mean_to_be_between",
            {"column": "nonexistent", "min_value": 0, "max_value": 100}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False

    def test_returns_float_observed_value(self, clean_df):
        exp = MeanBetweenExpectation(
            "expect_column_mean_to_be_between",
            {"column": "score", "min_value": 0.0, "max_value": 200.0}
        )
        result = exp.validate(clean_df)
        assert isinstance(result["observed_value"], float)


# ---------------------------------------------------------------------------
# RowCountBetweenExpectation
# ---------------------------------------------------------------------------

class TestRowCountBetweenExpectation:

    def test_success_row_count_in_range(self, clean_df):
        exp = RowCountBetweenExpectation(
            "expect_table_row_count_to_be_between",
            {"min_value": 3, "max_value": 10}
        )
        result = exp.validate(clean_df)
        assert result["success"] is True
        assert result["observed_value"] == 5

    def test_failure_too_few_rows(self, clean_df):
        exp = RowCountBetweenExpectation(
            "expect_table_row_count_to_be_between",
            {"min_value": 100, "max_value": 1000}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False
        assert result["observed_value"] == 5

    def test_failure_too_many_rows(self, clean_df):
        exp = RowCountBetweenExpectation(
            "expect_table_row_count_to_be_between",
            {"min_value": 1, "max_value": 3}
        )
        result = exp.validate(clean_df)
        assert result["success"] is False

    def test_exact_boundary_min(self, clean_df):
        # clean_df has exactly 5 rows
        exp = RowCountBetweenExpectation(
            "expect_table_row_count_to_be_between",
            {"min_value": 5, "max_value": 5}
        )
        result = exp.validate(clean_df)
        assert result["success"] is True

    def test_empty_dataframe(self):
        df = pd.DataFrame({"col": []})
        exp = RowCountBetweenExpectation(
            "expect_table_row_count_to_be_between",
            {"min_value": 1, "max_value": 100}
        )
        result = exp.validate(df)
        assert result["success"] is False
        assert result["observed_value"] == 0
