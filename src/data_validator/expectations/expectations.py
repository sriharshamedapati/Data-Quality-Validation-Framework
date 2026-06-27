"""
Concrete expectation implementations for the Data Quality Validation Framework.

Each class validates one specific data quality rule against a Pandas DataFrame.
All classes inherit from BaseExpectation and implement the validate() method.
"""

import pandas as pd
from typing import Any, List, Union

from .base import BaseExpectation


class NotNullExpectation(BaseExpectation):
    """
    Expect a column to contain no null/missing values.

    kwargs:
        column (str): The name of the column to check.

    Observed value: Integer count of null values found.
    """

    def validate(self, df) -> dict:
        column = self.kwargs.get("column")

        if not self._column_exists(df, column):
            return self._build_result(
                success=False,
                observed_value=f"Column '{column}' not found in dataset."
            )

        null_count = int(df[column].isnull().sum())
        success = null_count == 0

        return self._build_result(success=success, observed_value=null_count)


class UniqueExpectation(BaseExpectation):
    """
    Expect all values in a column to be unique (no duplicates).

    kwargs:
        column (str): The name of the column to check.

    Observed value: Integer count of duplicate rows found.
    """

    def validate(self, df) -> dict:
        column = self.kwargs.get("column")

        if not self._column_exists(df, column):
            return self._build_result(
                success=False,
                observed_value=f"Column '{column}' not found in dataset."
            )

        # Handle empty columns gracefully
        if len(df[column]) == 0:
            return self._build_result(success=True, observed_value=0)

        total_count = len(df[column])
        unique_count = len(df[column].drop_duplicates())
        duplicate_count = total_count - unique_count
        success = duplicate_count == 0

        return self._build_result(success=success, observed_value=duplicate_count)


class TypeExpectation(BaseExpectation):
    """
    Expect a column's data type to match a specified Pandas dtype string.

    kwargs:
        column (str): The name of the column to check.
        type_ (str): Expected Pandas dtype string (e.g., 'int64', 'float64', 'object').

    Observed value: The actual Pandas dtype string of the column.
    """

    def validate(self, df) -> dict:
        column = self.kwargs.get("column")
        expected_type = self.kwargs.get("type_")

        if not self._column_exists(df, column):
            return self._build_result(
                success=False,
                observed_value=f"Column '{column}' not found in dataset."
            )

        actual_type = str(df[column].dtype)
        success = actual_type == expected_type

        return self._build_result(success=success, observed_value=actual_type)


class InSetExpectation(BaseExpectation):
    """
    Expect all values in a column to belong to a predefined set.

    kwargs:
        column (str): The name of the column to check.
        value_set (list): The list of valid/allowed values.

    Observed value: Integer count of values NOT in the allowed set,
                    plus a list of the unexpected values found.
    """

    def validate(self, df) -> dict:
        column = self.kwargs.get("column")
        value_set = self.kwargs.get("value_set", [])

        if not self._column_exists(df, column):
            return self._build_result(
                success=False,
                observed_value=f"Column '{column}' not found in dataset."
            )

        # Find rows where the value is NOT in the allowed set
        mask = ~df[column].isin(value_set)
        unexpected_count = int(mask.sum())

        # Collect unique unexpected values for the observed value
        unexpected_values = df[column][mask].unique().tolist()
        # Convert numpy types to native Python for JSON serialization
        unexpected_values = [
            v.item() if hasattr(v, 'item') else v for v in unexpected_values
        ]

        success = unexpected_count == 0
        observed = {
            "unexpected_count": unexpected_count,
            "unexpected_values": unexpected_values
        }

        return self._build_result(success=success, observed_value=observed)


class BetweenExpectation(BaseExpectation):
    """
    Expect all non-null numeric values in a column to fall within [min_value, max_value].

    kwargs:
        column (str): The name of the column to check.
        min_value (numeric): The inclusive lower bound.
        max_value (numeric): The inclusive upper bound.

    Observed value: Integer count of rows that fall outside the range.
    """

    def validate(self, df) -> dict:
        column = self.kwargs.get("column")
        min_value = self.kwargs.get("min_value")
        max_value = self.kwargs.get("max_value")

        if not self._column_exists(df, column):
            return self._build_result(
                success=False,
                observed_value=f"Column '{column}' not found in dataset."
            )

        # Only evaluate non-null rows to avoid TypeError on NaN comparisons
        non_null_series = df[column].dropna()

        try:
            out_of_range_mask = (non_null_series < min_value) | (non_null_series > max_value)
            out_of_range_count = int(out_of_range_mask.sum())
        except TypeError as e:
            return self._build_result(
                success=False,
                observed_value=f"TypeError during range comparison: {str(e)}"
            )

        success = out_of_range_count == 0
        return self._build_result(success=success, observed_value=out_of_range_count)


class MeanBetweenExpectation(BaseExpectation):
    """
    Expect the mean of a numeric column to fall within [min_value, max_value].

    kwargs:
        column (str): The name of the column to check.
        min_value (numeric): The inclusive lower bound for the mean.
        max_value (numeric): The inclusive upper bound for the mean.

    Observed value: The exact calculated mean (float).
    """

    def validate(self, df) -> dict:
        column = self.kwargs.get("column")
        min_value = self.kwargs.get("min_value")
        max_value = self.kwargs.get("max_value")

        if not self._column_exists(df, column):
            return self._build_result(
                success=False,
                observed_value=f"Column '{column}' not found in dataset."
            )

        try:
            mean_val = float(df[column].mean())
        except TypeError as e:
            return self._build_result(
                success=False,
                observed_value=f"TypeError: Cannot compute mean on non-numeric column. {str(e)}"
            )
        except Exception as e:
            return self._build_result(
                success=False,
                observed_value=f"Error computing mean: {str(e)}"
            )

        success = min_value <= mean_val <= max_value
        return self._build_result(success=success, observed_value=mean_val)


class RowCountBetweenExpectation(BaseExpectation):
    """
    Expect the total number of rows in the table to fall within [min_value, max_value].

    kwargs:
        min_value (int): The inclusive minimum expected row count.
        max_value (int): The inclusive maximum expected row count.

    Observed value: The total integer row count of the DataFrame.
    """

    def validate(self, df) -> dict:
        min_value = self.kwargs.get("min_value")
        max_value = self.kwargs.get("max_value")

        row_count = len(df)
        success = min_value <= row_count <= max_value

        return self._build_result(success=success, observed_value=row_count)
