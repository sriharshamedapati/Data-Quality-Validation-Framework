"""
Command-Line Interface for the Data Quality Validation Framework.

Entry point: python -m src.data_validator run --config <yaml> --data <csv> [--output <json>]

Exit codes:
    0 — All expectations passed (overall_success: true)
    1 — One or more expectations failed, or a framework error occurred

Designed for integration with CI/CD pipelines (Airflow, Jenkins, GitHub Actions).
"""

import argparse
import sys
import traceback

from .config_manager import ConfigurationManager
from .connectors.connectors import CSVConnector
from .engine import ValidationEngine, generate_json_report
from .exceptions import ConfigurationError, DataValidationError


def create_parser() -> argparse.ArgumentParser:
    """
    Build and return the argument parser.

    Returns:
        Configured ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        prog="data-validator",
        description=(
            "Data Quality Validation Framework — "
            "Validate CSV data against a declarative expectation suite."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Validate data and print report to stdout
  python -m src.data_validator run --config examples/suite.yaml --data examples/data.csv

  # Validate and save report to a file
  python -m src.data_validator run --config examples/suite.yaml --data examples/data.csv --output report.json

  # Use JSON config instead of YAML
  python -m src.data_validator run --config examples/suite.json --data examples/data.csv

Exit codes:
  0  All expectations passed
  1  One or more expectations failed, or an error occurred
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # --- 'run' subcommand ---
    run_parser = subparsers.add_parser(
        "run",
        help="Run a validation suite against a CSV dataset.",
        description="Validate a CSV file against a YAML/JSON expectation suite.",
    )

    run_parser.add_argument(
        "--config",
        required=True,
        metavar="CONFIG_PATH",
        help="Path to the YAML or JSON expectation suite configuration file.",
    )

    run_parser.add_argument(
        "--data",
        required=True,
        metavar="DATA_PATH",
        help="Path to the CSV data file to validate.",
    )

    run_parser.add_argument(
        "--output",
        required=False,
        default=None,
        metavar="OUTPUT_PATH",
        help=(
            "Optional path to write the JSON validation report. "
            "If omitted, the report is printed to stdout."
        ),
    )

    run_parser.add_argument(
        "--verbose",
        action="store_true",
        default=False,
        help="Print additional status messages during validation.",
    )

    return parser


def run_validation(args) -> int:
    """
    Execute the full validation pipeline from CLI arguments.

    Args:
        args: Parsed argparse Namespace with config, data, output, verbose attributes.

    Returns:
        Exit code: 0 for success, 1 for failure or error.
    """
    verbose = getattr(args, "verbose", False)

    # Step 1: Parse configuration
    if verbose:
        print(f"[INFO] Loading configuration from: {args.config}", file=sys.stderr)

    try:
        config_manager = ConfigurationManager(args.config)
    except ConfigurationError as e:
        print(f"[ERROR] Configuration error: {e}", file=sys.stderr)
        return 1

    if verbose:
        print(
            f"[INFO] Loaded suite '{config_manager.dataset_name}' with "
            f"{len(config_manager.expectations)} expectation(s).",
            file=sys.stderr,
        )

    # Step 2: Set up CSV connector
    if verbose:
        print(f"[INFO] Loading data from: {args.data}", file=sys.stderr)

    connector = CSVConnector(args.data)

    # Step 3: Run validation
    if verbose:
        print("[INFO] Running validation suite...", file=sys.stderr)

    try:
        engine = ValidationEngine(config_manager, connector)
        report = engine.run()
    except DataValidationError as e:
        print(f"[ERROR] Data loading error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"[ERROR] Unexpected error during validation: {e}", file=sys.stderr)
        if verbose:
            traceback.print_exc(file=sys.stderr)
        return 1

    # Step 4: Output the report
    json_output = generate_json_report(report, output_path=args.output)

    if args.output:
        if verbose:
            print(f"[INFO] Report written to: {args.output}", file=sys.stderr)
        # Print a summary to stderr so stdout remains clean
        meta = report["meta"]
        status = "PASSED" if meta["overall_success"] else "FAILED"
        print(
            f"[{status}] Dataset: {meta['dataset_name']} | "
            f"Passed: {meta['passed_expectations']}/{meta['total_expectations']}",
            file=sys.stderr,
        )
    else:
        # Print JSON to stdout for piping
        print(json_output)

    # Step 5: Return exit code based on overall success
    return 0 if report["meta"]["overall_success"] else 1


def main(argv=None) -> int:
    """
    Main CLI entry point.

    Args:
        argv: Optional list of CLI arguments (for testing). Defaults to sys.argv.

    Returns:
        Exit code: 0 for success, 1 for failure.
    """
    parser = create_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 1

    if args.command == "run":
        return run_validation(args)

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
