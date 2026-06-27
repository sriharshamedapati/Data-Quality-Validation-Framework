"""
Configuration Manager for the Data Quality Validation Framework.

Reads declarative YAML/JSON suite files and translates them into
structured Python objects. Also validates the configuration schema
itself before handing off to the engine.
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, List

import yaml

from .exceptions import ConfigurationError


# Required top-level keys in any configuration file
REQUIRED_TOP_LEVEL_KEYS = {"dataset_name", "expectations"}

# Required keys within each expectation block
REQUIRED_EXPECTATION_KEYS = {"expectation_type", "kwargs"}


class ConfigurationManager:
    """
    Parses and validates a YAML or JSON expectation suite configuration file.

    Supports both .yaml/.yml and .json file extensions.
    Performs schema validation to catch malformed configs early,
    before any data is loaded or any expectation is instantiated.
    """

    def __init__(self, config_path: str):
        """
        Initialize the ConfigurationManager.

        Args:
            config_path: Path to the YAML or JSON configuration file.

        Raises:
            ConfigurationError: If the file cannot be found, parsed, or is invalid.
        """
        self.config_path = config_path
        self._raw_config: Dict[str, Any] = {}
        self._load()
        self._validate()

    def _load(self) -> None:
        """
        Load and parse the configuration file.

        Raises:
            ConfigurationError: If the file is missing, unreadable, or has
                                 unsupported format or syntax errors.
        """
        path = Path(self.config_path)

        if not path.exists():
            raise ConfigurationError(
                f"Configuration file not found: '{self.config_path}'"
            )

        extension = path.suffix.lower()

        try:
            with open(path, "r", encoding="utf-8") as f:
                if extension in (".yaml", ".yml"):
                    self._raw_config = yaml.safe_load(f) or {}
                elif extension == ".json":
                    self._raw_config = json.load(f)
                else:
                    raise ConfigurationError(
                        f"Unsupported configuration file format: '{extension}'. "
                        "Use .yaml, .yml, or .json."
                    )
        except yaml.YAMLError as e:
            raise ConfigurationError(
                f"YAML parsing error in '{self.config_path}': {str(e)}"
            )
        except json.JSONDecodeError as e:
            raise ConfigurationError(
                f"JSON parsing error in '{self.config_path}': {str(e)}"
            )
        except OSError as e:
            raise ConfigurationError(
                f"Cannot read configuration file '{self.config_path}': {str(e)}"
            )

    def _validate(self) -> None:
        """
        Validate the parsed configuration schema.

        Raises:
            ConfigurationError: If required keys are missing or malformed.
        """
        if not isinstance(self._raw_config, dict):
            raise ConfigurationError(
                "Configuration file must be a YAML/JSON mapping (dict), "
                f"got {type(self._raw_config).__name__}."
            )

        # Check top-level required keys
        missing_keys = REQUIRED_TOP_LEVEL_KEYS - set(self._raw_config.keys())
        if missing_keys:
            raise ConfigurationError(
                f"Configuration is missing required top-level keys: {sorted(missing_keys)}. "
                f"Found keys: {sorted(self._raw_config.keys())}"
            )

        # Validate dataset_name
        if not isinstance(self._raw_config.get("dataset_name"), str):
            raise ConfigurationError(
                "'dataset_name' must be a non-empty string."
            )

        # Validate expectations list
        expectations = self._raw_config.get("expectations")
        if not isinstance(expectations, list):
            raise ConfigurationError(
                "'expectations' must be a list/array, "
                f"got {type(expectations).__name__}."
            )

        if len(expectations) == 0:
            raise ConfigurationError(
                "'expectations' list is empty. Add at least one expectation."
            )

        # Validate each expectation block
        for i, expectation in enumerate(expectations):
            if not isinstance(expectation, dict):
                raise ConfigurationError(
                    f"Expectation at index {i} must be a mapping/dict, "
                    f"got {type(expectation).__name__}."
                )

            missing = REQUIRED_EXPECTATION_KEYS - set(expectation.keys())
            if missing:
                raise ConfigurationError(
                    f"Expectation at index {i} is missing keys: {sorted(missing)}. "
                    f"Each expectation must have 'expectation_type' and 'kwargs'."
                )

            if not isinstance(expectation.get("kwargs"), dict):
                raise ConfigurationError(
                    f"Expectation at index {i} ('expectation_type': "
                    f"'{expectation.get('expectation_type')}'): "
                    "'kwargs' must be a mapping/dict."
                )

    @property
    def dataset_name(self) -> str:
        """The name of the dataset being validated."""
        return self._raw_config["dataset_name"]

    @property
    def expectations(self) -> List[Dict[str, Any]]:
        """List of raw expectation configuration blocks."""
        return self._raw_config["expectations"]

    @property
    def raw_config(self) -> Dict[str, Any]:
        """The full parsed configuration dictionary."""
        return self._raw_config

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a value from the configuration.

        Args:
            key: The configuration key.
            default: Default value if key is not present.

        Returns:
            The configuration value, or default.
        """
        return self._raw_config.get(key, default)
