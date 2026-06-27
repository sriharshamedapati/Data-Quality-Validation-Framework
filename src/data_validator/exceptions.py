"""
Custom exceptions for the Data Quality Validation Framework.
"""


class DataValidationError(Exception):
    """
    Raised when a data loading or validation operation fails at the framework level.
    Wraps underlying exceptions (FileNotFoundError, CSV parse errors, etc.)
    to provide clean, user-friendly error messages.
    """
    pass


class ConfigurationError(Exception):
    """
    Raised when the configuration file is missing required fields,
    has an invalid schema, or cannot be parsed.
    """
    pass


class ExpectationNotFoundError(Exception):
    """
    Raised when the configuration references an expectation_type
    that is not registered in the Expectation Registry.
    """
    pass
