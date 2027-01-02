"""Compare the index that each input grows from between two installs.

``policyengine-core compare-versions --parts systems`` compares every parameter.
This compares what it doesn't: which index each variable and each dataset column
grows from, and that index's dated values. It reads the index a dataset column
gets from ``policyengine_us/data/economic_assumptions.py`` and the one its
variable names, in the default system, and it loads no dataset.

Run it once in each environment, then compare the two files:

    <baseline python> scripts/compare_input_uprating.py record baseline.json
    <candidate python> scripts/compare_input_uprating.py record candidate.json
    python scripts/compare_input_uprating.py compare baseline.json candidate.json

Values are compared exactly. The comparison exits with 1 if anything differs,
except that one side may have a null before an index's first value; it lists
each of those.
"""

import argparse
import json
import sys
from pathlib import Path


def dated_values(index):
    """An index's dated values, oldest first, each as text that is exact."""
    entries = sorted((entry.instant_str, entry.value) for entry in index.values_list)
    return [[instant, repr(value)] for instant, value in entries]


def record(output):
    from policyengine_core.parameters.operations.get_parameter import get_parameter

    from policyengine_us.data.economic_assumptions import (
        MICRODATA_UPRATING_OVERRIDES,
        _uprating_parameter,
    )
    from policyengine_us.system import CountryTaxBenefitSystem

    system = CountryTaxBenefitSystem()
    names = sorted(set(system.variables) | set(MICRODATA_UPRATING_OVERRIDES))
    inputs = {}
    indexes = {}
    for name in names:
        variable = system.variables.get(name)
        column_index = _uprating_parameter(name, system)
        variable_index = getattr(variable, "uprating", None)
        if column_index is None and variable_index is None:
            continue
        inputs[name] = {
            "dataset column": None if column_index is None else column_index.name,
            "variable": variable_index,
        }
        if column_index is not None:
            indexes[column_index.name] = dated_values(column_index)
        if variable_index is not None:
            indexes[variable_index] = dated_values(
                get_parameter(system.parameters, variable_index)
            )
    Path(output).write_text(json.dumps({"inputs": inputs, "indexes": indexes}))
    print(f"{len(inputs)} inputs grow from {len(indexes)} indexes")


def without_first_null(values):
    return values[1:] if values and values[0][1] == "None" else values


def compare(baseline_file, candidate_file):
    baseline = json.loads(Path(baseline_file).read_text())
    candidate = json.loads(Path(candidate_file).read_text())
    if not all(record[part] for record in (baseline, candidate) for part in record):
        print("A record is empty, so nothing was compared")
        return 1
    differences = 0
    for name in sorted(baseline["inputs"].keys() | candidate["inputs"].keys()):
        before = baseline["inputs"].get(name)
        after = candidate["inputs"].get(name)
        if before != after:
            differences += 1
            print(f"{name}: grows from {before} on the baseline, {after} after")
    for name in sorted(baseline["indexes"].keys() | candidate["indexes"].keys()):
        before = baseline["indexes"].get(name)
        after = candidate["indexes"].get(name)
        if before == after:
            continue
        if before and after and without_first_null(before) == without_first_null(after):
            print(f"{name}: one side has a null before the first value (allowed)")
            continue
        differences += 1
        print(f"{name}: the index's dated values differ")
    dated = sum(len(values) for values in candidate["indexes"].values())
    print(
        f"{differences} differences: {len(candidate['inputs'])} inputs, "
        f"{len(candidate['indexes'])} indexes, {dated} dated values"
    )
    return 1 if differences else 0


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("record").add_argument("output")
    compare_command = commands.add_parser("compare")
    compare_command.add_argument("baseline")
    compare_command.add_argument("candidate")
    arguments = parser.parse_args()
    if arguments.command == "record":
        record(arguments.output)
        return 0
    return compare(arguments.baseline, arguments.candidate)


if __name__ == "__main__":
    sys.exit(main())
