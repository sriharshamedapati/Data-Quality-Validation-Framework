"""
Base Expectation abstract class.
All expectations must inherit from BaseExpectation and implement validate().
This enforces a strict contract enabling plug-and-play extensibility.
"""

from abc import ABC, abstractmethod
from typing import Any


class BaseExpectation(ABC):
    """
    Abstract base class for all data quality expectations.

    Subclasses must implement the validate() method which executes
    the expectation against a Pandas DataFrame and returns a standardized
    result dictionary.

    This design uses the Template Method pattern — the engine calls
    .validate(df) without knowing what specific check is being performed.
    """

    def __init__(self, expectation_type: str, kwargs: dict):
        """
        Initialize the expectation.

        Args:
            expectation_type: The string name identifier for this expectation.
            kwargs: A dictionary of parameters specific to this expectation
                    (e.g., {"column": "user_id"}).
        """
        self.expectation_type = expectation_type
        self.kwargs = kwargs

    @abstractmethod
    def validate(self, df) -> dict:
        """
        Execute the expectation against the provided DataFrame.

        Args:
            df: A Pandas DataFrame to validate.

        Returns:
            A dictionary with the following keys:
                - success (bool): True if the expectation passed.
                - expectation_type (str): The name of this expectation.
                - kwargs (dict): The input parameters used.
                - observed_value (Any): The actual value computed during validation
                  (e.g., null count, mean, actual dtype). Used for debugging.
        """
        pass

    def _build_result(self, success: bool, observed_value: Any) -> dict:
        """
        Helper method to construct the standardized result dictionary.

        Args:
            success: Whether the expectation passed.
            observed_value: The computed value from the dataset.

        Returns:
            Standardized result dict conforming to the JSON Report Schema.
        """
        return {
            "expectation_type": self.expectation_type,
            "kwargs": self.kwargs,
            "success": success,
            "observed_value": observed_value,
        }

    def _column_exists(self, df, column: str) -> bool:
        """
        Check if a column exists in the DataFrame.

        Args:
            df: The DataFrame to check.
            column: The column name to look for.

        Returns:
            True if the column exists, False otherwise.
        """
        return column in df.columns
