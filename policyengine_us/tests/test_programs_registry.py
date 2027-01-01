"""Structural guards for the program registry (programs.yaml).

The registry is served through the /us/metadata API as ``modelled_policies``
and renders the model coverage page, so every model reference in it has to
point at something the model defines. Two failure modes have shipped before:
1. A ``variable`` that the model does not define (DC LIHEAP listed
   ``dc_liheap``, but the benefit variable is ``dc_liheap_payment``).
2. A ``parameter_prefix`` that resolves to no parameter node (Riverside County
   LIHEAP listed ``gov.local.ca.riv.liheap``; its parameters live under
   ``gov.local.ca.riv.cap.liheap``).
"""

from collections import Counter
from pathlib import Path

import pytest
import yaml

REGISTRY = Path(__file__).parent.parent / "programs.yaml"

STATUSES = {"complete", "partial", "in_progress"}


def registry_entries():
    """(label, state or None, entry) for every program and state implementation.

    A state implementation's label includes its name, since a program can list
    more than one implementation for a state (Washington's two ECEAPs).
    """
    programs = yaml.safe_load(REGISTRY.read_text())["programs"]
    entries = []
    for program in programs:
        entries.append((program["id"], None, program))
        for implementation in program.get("state_implementations") or []:
            state = implementation["state"]
            label = f"{program['id']}/{state}/{implementation['name']}"
            entries.append((label, state, implementation))
    return entries


ENTRIES = registry_entries()
ENTRIES_BY_LABEL = {label: entry for label, _, entry in ENTRIES}


def references(field):
    return [
        pytest.param(label, entry[field], id=label)
        for label, _, entry in ENTRIES
        if field in entry
    ]


@pytest.fixture(scope="module")
def system():
    from policyengine_us.system import system

    return system


def parameter_prefix_resolves(system, prefix):
    try:
        system.parameters.get_child(prefix)
    except ValueError:
        return False
    return True


def test_entry_labels_are_unique():
    counts = Counter(label for label, _, _ in ENTRIES)
    duplicates = sorted(label for label, count in counts.items() if count > 1)
    assert not duplicates, f"Duplicate program ids or implementations: {duplicates}"


def test_pell_grant_coverage_notes_report_historical_limits():
    pell_grant = ENTRIES_BY_LABEL["pell_grant"]
    assert pell_grant["verified_start_year"] == 2023
    assert "Maximum award and EFC eligibility limit from 2015" in pell_grant["notes"]


@pytest.mark.parametrize(
    "label, entry",
    [pytest.param(label, entry, id=label) for label, _, entry in ENTRIES],
)
def test_status_is_known(label, entry):
    assert entry["status"] in STATUSES, (
        f"{label} has status {entry['status']!r}; the registry uses "
        f"{sorted(STATUSES)}. List a program only once work on it has started."
    )


def test_state_implementations_name_valid_states():
    from policyengine_us.variables.household.demographic.geographic.state_code import (
        StateCode,
    )

    valid = {state.value for state in StateCode}
    invalid = sorted(
        label for label, state, _ in ENTRIES if state is not None and state not in valid
    )
    assert not invalid, f"Unknown state codes: {invalid}"


@pytest.mark.parametrize("label, variable", references("variable"))
def test_variable_is_defined(system, label, variable):
    assert variable in system.variables, (
        f"{label} names variable {variable!r}, which the model does not define."
    )


@pytest.mark.parametrize("label, prefix", references("parameter_prefix"))
def test_parameter_prefix_resolves(system, label, prefix):
    assert parameter_prefix_resolves(system, prefix), (
        f"{label} names parameter_prefix {prefix!r}, which resolves to no "
        "parameter node."
    )


def test_aca_historical_estimates_do_not_extend_verified_coverage():
    # Historical premium estimates and supplied 2014 inputs do not verify
    # ordinary household calculations for those years.
    assert ENTRIES_BY_LABEL["aca_subsidies"]["verified_start_year"] == 2024


@pytest.mark.parametrize("variable", ["co_dac", "mn_special_refund"])
def test_property_relief_program_is_listed(variable):
    assert ENTRIES_BY_LABEL[variable]["variable"] == variable
