"""
Validation Engine — the core orchestrator of the Data Quality Framework.

The engine coordinates all components:
  1. Loads data via the connector.
  2. Instantiates expectations from the registry.
  3. Executes each expectation with fault isolation.
  4. Aggregates results into a structured JSON report.
"""

import json
import traceback
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from .config_manager import ConfigurationManager
from .connectors.connectors import BaseConnector, CSVConnector, InMemoryConnector
from .exceptions import DataValidationError, ExpectationNotFoundError
from .expectations import EXPECTATION_REGISTRY


class ValidationEngine:
    """
    Orchestrates the full data quality validation pipeline.

    Can be used via the CLI (CSV-based) or as a library (in-memory DataFrame).
    Each expectation is executed in isolation — a crash in one expectation
    does NOT stop the validation of remaining expectations.

    Usage as a library (in-memory):
        engine = ValidationEngine(config_manager, InMemoryConnector(df))
        report = engine.run()

    Usage from CLI (CSV):
        engine = ValidationEngine(config_manager, CSVConnector(csv_path))
        report = engine.run()
    """

    def __init__(
        self,
        config_manager: ConfigurationManager,
        connector: BaseConnector,
        expectation_registry: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize the ValidationEngine.

        Args:
            config_manager: A ConfigurationManager instance with parsed config.
            connector: A data connector implementing BaseConnector.get_dataframe().
            expectation_registry: Optional custom registry dict mapping
                                   expectation_type strings to classes.
                                   Defaults to the built-in EXPECTATION_REGISTRY.
        """
        self.config_manager = config_manager
        self.connector = connector
        self.registry = expectation_registry or EXPECTATION_REGISTRY

    def run(self) -> Dict[str, Any]:
        """
        Execute the full validation suite and return the JSON report dict.

        Steps:
          1. Load the DataFrame from the connector.
          2. Loop over expectation configs.
          3. Look up each expectation class in the registry.
          4. Execute each expectation with fault isolation.
          5. Aggregate into final report structure.

        Returns:
            A dictionary conforming to the JSON Report Schema Contract:
            {
                "meta": { "timestamp", "dataset_name", "overall_success" },
                "results": [ { "expectation_type", "kwargs", "success", "observed_value" } ]
            }

        Raises:
            DataValidationError: If the data cannot be loaded.
        """
        # Step 1: Load data
        df = self.connector.get_dataframe()

        # Step 2: Execute expectations
        results = []
        for expectation_config in self.config_manager.expectations:
            result = self._execute_single_expectation(df, expectation_config)
            results.append(result)

        # Step 3: Determine overall success
        overall_success = all(r["success"] for r in results)

        # Step 4: Build the report
        report = {
            "meta": {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "dataset_name": self.config_manager.dataset_name,
                "overall_success": overall_success,
                "total_expectations": len(results),
                "passed_expectations": sum(1 for r in results if r["success"]),
                "failed_expectations": sum(1 for r in results if not r["success"]),
            },
            "results": results,
        }

        return report

    def _execute_single_expectation(
        self, df: pd.DataFrame, expectation_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute a single expectation with full fault isolation.

        If ANY exception occurs during instantiation or validation of this
        expectation, it is caught here. The engine marks the expectation as
        failed with the error message and continues to the next one.

        Args:
            df: The DataFrame to validate.
            expectation_config: A dict with 'expectation_type' and 'kwargs'.

        Returns:
            A standardized result dictionary (always, even on internal errors).
        """
        expectation_type = expectation_config.get("expectation_type", "unknown")
        kwargs = expectation_config.get("kwargs", {})

        try:
            # Look up the class in the registry
            if expectation_type not in self.registry:
                raise ExpectationNotFoundError(
                    f"Expectation '{expectation_type}' is not registered. "
                    f"Available types: {sorted(self.registry.keys())}"
                )

            expectation_class = self.registry[expectation_type]

            # Instantiate and execute
            expectation_instance = expectation_class(
                expectation_type=expectation_type,
                kwargs=kwargs,
            )
            result = expectation_instance.validate(df)
            return result

        except ExpectationNotFoundError as e:
            return {
                "expectation_type": expectation_type,
                "kwargs": kwargs,
                "success": False,
                "observed_value": f"ExpectationNotFoundError: {str(e)}",
            }
        except Exception as e:
            # Catch-all fault isolation: any unexpected exception is logged
            # as a failed result, and processing continues.
            error_msg = f"{type(e).__name__}: {str(e)}"
            return {
                "expectation_type": expectation_type,
                "kwargs": kwargs,
                "success": False,
                "observed_value": f"INTERNAL ERROR — {error_msg}",
            }

    def run_on_dataframe(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Convenience method: run validation directly on an in-memory DataFrame.

        This bypasses the connector entirely and validates the provided DataFrame
        against the configured expectation suite. Useful for mid-pipeline usage.

        Args:
            df: An already-instantiated Pandas DataFrame.

        Returns:
            The same structured JSON report dict as run().
        """
        # Temporarily replace connector with in-memory connector
        original_connector = self.connector
        self.connector = InMemoryConnector(df)
        try:
            return self.run()
        finally:
            self.connector = original_connector


def generate_json_report(report: Dict[str, Any], output_path: Optional[str] = None) -> str:
    """
    Serialize the report dictionary to a formatted JSON string.

    Args:
        report: The report dictionary from ValidationEngine.run().
        output_path: If provided, write the JSON to this file path.
                     If None, the JSON string is returned but not written.

    Returns:
        The formatted JSON string (always returned regardless of output_path).
    """
    json_string = json.dumps(report, indent=2, default=_json_serializer)

    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(json_string)

    return json_string


def _json_serializer(obj: Any) -> Any:
    """
    Custom JSON serializer for types not natively handled by json.dumps.
    Handles numpy types, datetime objects, etc.
    """
    import numpy as np

    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.ndarray,)):
        return obj.tolist()
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
