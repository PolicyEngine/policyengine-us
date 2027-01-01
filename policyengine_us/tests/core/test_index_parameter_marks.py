"""policyengine-us marks each index its amounts and inputs grow from, and
keeps no copy of the payroll cap.

A parameter marked ``index_parameter: true`` is one whose values a run's
current-law side takes from the run (core's ``Simulation.current_law_system``).
Amounts and inputs grow from it, so a reform that changes it, such as a
Trustees economic-assumption reform, changes what current law grows to as
well. An amount set in law is never marked, even where other amounts grow
from it: a reform to it is a policy change, which must not reach current law.

Cost: the tests read the shared system's tree, and the Trustees test derives
one reform system for each reform, about five seconds each.
"""

import pytest
from policyengine_core.parameters import Parameter, RemovedParameterError
from policyengine_core.parameters.growth import (
    get_uprating_dependency_name,
    read_calculated,
)
from policyengine_core.reforms import Reform
from policyengine_core.taxbenefitsystems.index_parameters import (
    INDEX_PARAMETER_KEY,
)

from policyengine_us.data.economic_assumptions import (
    MICRODATA_UPRATING_OVERRIDES,
    _uprating_parameter,
)
from policyengine_us.reforms.ssa import (
    apply_trustees_2025_economic_assumptions,
    trustees_2026_economic_assumptions_reform,
)
from policyengine_us.system import system
from policyengine_us.tools.per_capita_uprating import DERIVED_FROM, POPULATION_PATH

PAYROLL_CAP = "gov.irs.payroll.social_security.cap"

# Amounts set in law that a parameter or an input grows from. None is marked.
LAW_AMOUNTS = {
    "gov.irs.gross_income.health_savings_account_contributions.limit.family": (
        "The family contribution limit for health savings accounts, set in "
        "law. Households' contributions grow with it, so a reform to the "
        "limit is a policy change."
    ),
}

# The copies the system's constructor made of the payroll cap. The owners'
# draw option and the employer payroll-tax response read current law's cap.
REMOVED_CAP_COPIES = (
    "gov.contrib.ssa.owners_draw.current_law_cap",
    "gov.simulation.employer_payroll_tax_incidence.current_law_cap",
)

# Trustees reforms that write parameters other than indexes, with the reason.
NOT_CHECKED_TRUSTEES_REFORMS = {
    "trustees_core_thresholds_reform": (
        "It puts gov.irs amounts set in law on wage growth from 2035, which "
        "changes which index they follow: a policy change, not an index's "
        "values."
    ),
}


def _is_marked(parameter) -> bool:
    return parameter.metadata.get(INDEX_PARAMETER_KEY) is True


def _parameters(tree):
    return [
        parameter
        for parameter in tree.get_descendants()
        if isinstance(parameter, Parameter)
    ]


def _grown_from(tree, variables) -> dict[str, str]:
    """Every path a parameter or an input grows from, with one reader of it.

    They are the paths that uprating blocks name, those that variables'
    ``uprating`` names, those that survey columns age with, and, for each
    marked parameter calculated from others, the parameters it is
    calculated from.
    """
    readers = {}
    for parameter in _parameters(tree):
        index = get_uprating_dependency_name(parameter)
        if index is not None:
            readers.setdefault(index, parameter.name)
    for name, variable in variables.items():
        if getattr(variable, "uprating", None):
            readers.setdefault(variable.uprating, f"variable {name}")
    for column in MICRODATA_UPRATING_OVERRIDES:
        index = _uprating_parameter(column, system)
        if index is not None:
            readers.setdefault(index.name, f"survey column {column}")
    unread = list(readers)
    while unread:
        path = unread.pop()
        parameter = tree.get_child(path)
        if not isinstance(parameter, Parameter) or not _is_marked(parameter):
            continue
        calculated = read_calculated(parameter)
        inputs = [] if calculated is None else list(calculated.inputs)
        if parameter.metadata.get(DERIVED_FROM):
            # A per-capita series: its total divided by the population.
            inputs += [parameter.metadata[DERIVED_FROM], POPULATION_PATH]
        for input_path in inputs:
            if input_path not in readers:
                readers[input_path] = path
                unread.append(input_path)
    return readers


def test_every_index_parameter_is_marked():
    tree = system.parameters
    unmarked = {}
    for path, reader in sorted(_grown_from(tree, system.variables).items()):
        if path in LAW_AMOUNTS:
            continue
        parameter = tree.get_child(path)
        metadata = parameter.metadata
        if not _is_marked(parameter) or metadata.get("economy") is False:
            unmarked[path] = {
                "read by": reader,
                INDEX_PARAMETER_KEY: metadata.get(INDEX_PARAMETER_KEY),
                "economy": metadata.get("economy"),
            }
    assert unmarked == {}


def test_law_amounts_are_not_marked():
    for path in LAW_AMOUNTS:
        assert not _is_marked(system.parameters.get_child(path)), path


def _trustees_2025_reform():
    def modify_parameters(parameters):
        apply_trustees_2025_economic_assumptions(parameters)
        return parameters

    class reform(Reform):
        def apply(self):
            self.modify_parameters(modify_parameters)

    return reform


TRUSTEES_REFORMS = {
    "2025": _trustees_2025_reform,
    "2026": lambda: trustees_2026_economic_assumptions_reform,
}


@pytest.mark.parametrize("trustees_year", sorted(TRUSTEES_REFORMS))
def test_trustees_reforms_write_only_index_parameters(trustees_year):
    reform_system = system.derive_reform_system(TRUSTEES_REFORMS[trustees_year]())
    written = [
        parameter
        for parameter in _parameters(reform_system.parameters)
        if parameter.reform_values
    ]
    assert written, "the reform writes no parameter"
    assert [parameter.name for parameter in written if not _is_marked(parameter)] == []


@pytest.mark.parametrize("path", REMOVED_CAP_COPIES)
def test_payroll_cap_copies_are_removed(path):
    with pytest.raises(RemovedParameterError) as raised:
        system.parameters.get_child(path)
    message = str(raised.value)
    assert PAYROLL_CAP in message
    assert "parameters.current_law(period)" in message
    *folders, name = path.split(".")
    node = system.parameters("2026-01-01")
    for folder in folders:
        node = getattr(node, folder)
    with pytest.raises(RemovedParameterError):
        getattr(node, name)
    with pytest.raises(RemovedParameterError):
        system.derive_reform_system(
            Reform.from_dict({path: {"2026-01-01.2100-12-31": 1}}, country_id="us")
        )
