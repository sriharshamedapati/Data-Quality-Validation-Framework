"""
Data Connector implementations using the Strategy Pattern.

The ValidationEngine only ever interacts with connectors via get_dataframe().
It doesn't care whether the data comes from a CSV, a database, or an API.
This separation of concerns makes the engine infinitely extensible.
"""

from abc import ABC, abstractmethod
import pandas as pd

from ..exceptions import DataValidationError


class BaseConnector(ABC):
    """
    Abstract base class for all data connectors.
    Subclasses must implement get_dataframe() to return a Pandas DataFrame.
    """

    @abstractmethod
    def get_dataframe(self) -> pd.DataFrame:
        """
        Load and return data as a Pandas DataFrame.

        Returns:
            A Pandas DataFrame containing the dataset to validate.

        Raises:
            DataValidationError: If the data cannot be loaded for any reason.
        """
        pass


class CSVConnector(BaseConnector):
    """
    Loads data from a local CSV file into a Pandas DataFrame.

    Handles common CSV loading errors gracefully, converting them into
    DataValidationError with user-friendly messages instead of raw tracebacks.
    """

    def __init__(self, filepath: str, **read_csv_kwargs):
        """
        Initialize the CSV connector.

        Args:
            filepath: Path to the CSV file.
            **read_csv_kwargs: Additional keyword arguments passed to pd.read_csv()
                               (e.g., sep=';', encoding='latin-1').
        """
        self.filepath = filepath
        self.read_csv_kwargs = read_csv_kwargs

    def get_dataframe(self) -> pd.DataFrame:
        """
        Read the CSV file into a DataFrame.

        Returns:
            A Pandas DataFrame populated from the CSV.

        Raises:
            DataValidationError: Wraps FileNotFoundError, EmptyDataError,
                                  UnicodeDecodeError, and ParserError.
        """
        try:
            df = pd.read_csv(self.filepath, **self.read_csv_kwargs)
            return df
        except FileNotFoundError:
            raise DataValidationError(
                f"CSV file not found: '{self.filepath}'. "
                "Please check the path and try again."
            )
        except pd.errors.EmptyDataError:
            raise DataValidationError(
                f"CSV file is empty or contains no valid data: '{self.filepath}'."
            )
        except UnicodeDecodeError as e:
            raise DataValidationError(
                f"Encoding error reading '{self.filepath}': {str(e)}. "
                "Try specifying encoding='latin-1' or encoding='utf-8-sig'."
            )
        except pd.errors.ParserError as e:
            raise DataValidationError(
                f"Failed to parse CSV file '{self.filepath}': {str(e)}. "
                "The file may be malformed or use a non-standard delimiter."
            )
        except Exception as e:
            raise DataValidationError(
                f"Unexpected error loading CSV '{self.filepath}': {str(e)}"
            )


class InMemoryConnector(BaseConnector):
    """
    Wraps an already-existing Pandas DataFrame for validation.

    This connector is critical for mid-pipeline usage where the data
    is already loaded into memory (e.g., after a transformation step).
    No file I/O is performed.
    """

    def __init__(self, dataframe: pd.DataFrame):
        """
        Initialize the in-memory connector.

        Args:
            dataframe: An already-instantiated Pandas DataFrame.

        Raises:
            DataValidationError: If the provided object is not a DataFrame.
        """
        if not isinstance(dataframe, pd.DataFrame):
            raise DataValidationError(
                f"InMemoryConnector requires a Pandas DataFrame, "
                f"got {type(dataframe).__name__} instead."
            )
        self._dataframe = dataframe

    def get_dataframe(self) -> pd.DataFrame:
        """
        Return the in-memory DataFrame.

        Returns:
            The DataFrame provided at initialization.
        """
        return self._dataframe
