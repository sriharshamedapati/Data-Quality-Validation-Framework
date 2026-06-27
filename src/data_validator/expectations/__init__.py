"""
Expectation Registry and package exports.

The registry is a simple dictionary mapping string names (as used in YAML/JSON configs)
to their corresponding Expectation classes. This is the core of the plug-and-play
extensibility — adding a new expectation requires only adding one entry here.
"""

from .base import BaseExpectation
from .expectations import (
    NotNullExpectation,
    UniqueExpectation,
    TypeExpectation,
    InSetExpectation,
    BetweenExpectation,
    MeanBetweenExpectation,
    RowCountBetweenExpectation,
)

# The Expectation Registry: maps config string names → Expectation classes.
# To add a custom expectation:
#   1. Create a class inheriting from BaseExpectation in expectations.py (or a new file).
#   2. Import it here.
#   3. Add an entry below: "expect_my_custom_rule": MyCustomExpectation
EXPECTATION_REGISTRY = {
    "expect_column_to_not_be_null": NotNullExpectation,
    "expect_column_values_to_be_unique": UniqueExpectation,
    "expect_column_values_to_be_of_type": TypeExpectation,
    "expect_column_values_to_be_in_set": InSetExpectation,
    "expect_column_values_to_be_between": BetweenExpectation,
    "expect_column_mean_to_be_between": MeanBetweenExpectation,
    "expect_table_row_count_to_be_between": RowCountBetweenExpectation,
}

__all__ = [
    "BaseExpectation",
    "NotNullExpectation",
    "UniqueExpectation",
    "TypeExpectation",
    "InSetExpectation",
    "BetweenExpectation",
    "MeanBetweenExpectation",
    "RowCountBetweenExpectation",
    "EXPECTATION_REGISTRY",
]
