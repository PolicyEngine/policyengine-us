"""Check ``reform_is_active`` and the reform factories that call it.

A factory installs its reform for the whole simulation when the reform is on
in any of the STRUCTURAL_REFORM_CHECK_YEARS years from the start period. The
factories below used to read only the start period, so a reform switched on
from a later year never applied, even in the years it was on.

The helper tests build small parameter trees and need no tax-benefit system.
The factory tests clone one ``gov.contrib`` subtree and clear its ``parent``
back-reference, as ``test_abolish_snap_bbce_activation.py`` does, so the
update does not reach the shared parameter tree. One simulation test builds a
reformed system the way the app does, with a dated ``Reform.from_dict``.
"""

from types import SimpleNamespace

import pytest

from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform
from policyengine_us import Simulation
from policyengine_us.reforms.biden.budget_2025.capital_gains_tax_increase import (
    create_capital_gains_tax_increase_reform,
)
from policyengine_us.reforms.biden.budget_2025.medicare_and_investment_tax_increase import (
    create_medicare_and_investment_tax_increase_reform,
)
from policyengine_us.reforms.congress.tlaib.boost.boost_middle_class_tax_credit import (
    create_boost_middle_class_tax_credit_reform,
)
from policyengine_us.reforms.congress.tlaib.end_child_poverty_act import (
    create_end_child_poverty_act_reform,
)
from policyengine_us.reforms.ctc.ctc_older_child_supplement import (
    create_ctc_older_child_supplement_reform,
)
from policyengine_us.reforms.dc_kccatc import create_dc_kccatc_reform
from policyengine_us.reforms.dc_tax_threshold_joint_ratio import (
    create_dc_tax_threshold_joint_ratio_reform,
)
from policyengine_us.reforms.eitc.halve_joint_eitc_phase_out_rate import (
    create_halve_joint_eitc_phase_out_rate_reform,
)
from policyengine_us.reforms.harris.capital_gains.harris_capital_gains import (
    create_harris_capital_gains_reform,
)
from policyengine_us.reforms.harris.lift.middle_class_tax_credit import (
    create_middle_class_tax_credit_reform,
)
from policyengine_us.reforms.harris.rent_relief_act.rent_relief_tax_credit import (
    create_rent_relief_tax_credit_reform,
)
from policyengine_us.reforms.local.nyc.stc.adjust_income_limit_by_filing_status_and_eligibility_by_children import (
    create_adjust_income_limit_by_filing_status_and_eligibility_by_children_reform,
)
from policyengine_us.reforms.snap.abolish_snap_deductions import (
    create_abolish_snap_deductions_reform,
)
from policyengine_us.reforms.snap.abolish_snap_net_income_test import (
    create_abolish_snap_net_income_test_reform,
)
from policyengine_us.reforms.states.mn.walz.mn_walz_hf1938 import (
    create_mn_walz_hf1938_repeal_reform,
)
from policyengine_us.reforms.states.ny.a04038.ny_a04038_enhanced_escc_infants import (
    create_ny_a04038_enhanced_escc_infants_reform,
)
from policyengine_us.reforms.states.ny.a06774.ny_a06774_enhanced_cdcc import (
    create_ny_a06774_enhanced_cdcc_reform,
)
from policyengine_us.reforms.states.ny.s04487.ny_s04487_newborn_credit import (
    create_ny_s04487_newborn_credit_reform,
)
from policyengine_us.reforms.states.ny.wftc.ny_working_families_tax_credit import (
    create_ny_working_families_tax_credit_reform,
)
from policyengine_us.reforms.states.oregon.rebate.or_rebate_state_tax_exempt import (
    create_or_rebate_state_tax_exempt_reform,
)
from policyengine_us.reforms.tax_exempt.tax_exempt_reform import (
    create_tax_exempt_reform,
)
from policyengine_us.system import DEFAULT_START_DATE, system
from policyengine_us.tools.parameters import (
    STRUCTURAL_REFORM_CHECK_YEARS,
    reform_is_active,
)

START_YEAR = int(DEFAULT_START_DATE[:4])
LAST_CHECKED_YEAR = START_YEAR + STRUCTURAL_REFORM_CHECK_YEARS - 1
# A year after the start year and inside the checked years.
LATER_YEAR = START_YEAR + 3


def _tree(leaf_values, *path):
    """A parameter tree with one leaf at ``path`` holding ``leaf_values``."""
    data = {"values": leaf_values}
    for name in reversed(path):
        data = {name: data}
    return ParameterNode("", data=data)


def _switch(*years_on):
    """Values of a toggle that is on in exactly the years given."""
    values = {"2015-01-01": False}
    for year in years_on:
        values[f"{year}-01-01"] = True
        values.setdefault(f"{year + 1}-01-01", False)
    return values


IN_EFFECT = ("gov", "contrib", "demo", "in_effect")
IN_EFFECT_PATH = ".".join(IN_EFFECT)


def test__given_switch_off_in_every_year__then_inactive():
    parameters = _tree(_switch(), *IN_EFFECT)

    assert not reform_is_active(parameters, DEFAULT_START_DATE, IN_EFFECT_PATH)


def test__given_switch_on_from_start_year__then_active():
    parameters = _tree({"2015-01-01": False, f"{START_YEAR}-01-01": True}, *IN_EFFECT)

    assert reform_is_active(parameters, DEFAULT_START_DATE, IN_EFFECT_PATH)


@pytest.mark.parametrize("year", [START_YEAR + 1, LATER_YEAR, LAST_CHECKED_YEAR])
def test__given_switch_on_only_in_a_later_checked_year__then_active(year):
    parameters = _tree(_switch(year), *IN_EFFECT)

    assert reform_is_active(parameters, DEFAULT_START_DATE, IN_EFFECT_PATH)


def test__given_switch_on_only_after_last_checked_year__then_inactive():
    parameters = _tree(
        {"2015-01-01": False, f"{LAST_CHECKED_YEAR + 1}-01-01": True}, *IN_EFFECT
    )

    assert not reform_is_active(parameters, DEFAULT_START_DATE, IN_EFFECT_PATH)


def test__given_switch_on_only_before_start_year__then_inactive():
    parameters = _tree(_switch(START_YEAR - 2, START_YEAR - 1), *IN_EFFECT)

    assert not reform_is_active(parameters, DEFAULT_START_DATE, IN_EFFECT_PATH)


@pytest.mark.parametrize(
    "period", [START_YEAR, str(START_YEAR), DEFAULT_START_DATE, f"{LATER_YEAR}-01"]
)
def test__given_year_month_or_day_period__then_checks_from_its_year(period):
    parameters = _tree(_switch(LATER_YEAR), *IN_EFFECT)

    assert reform_is_active(parameters, period, IN_EFFECT_PATH)
    assert not reform_is_active(parameters, LATER_YEAR + 1, IN_EFFECT_PATH)


def test__given_condition__then_applied_to_each_years_value():
    rate = ("gov", "contrib", "demo", "rate")
    parameters = _tree({"2015-01-01": 0, f"{LATER_YEAR}-01-01": 0.5}, *rate)

    def above_zero(value):
        return value > 0

    assert reform_is_active(parameters, DEFAULT_START_DATE, ".".join(rate), above_zero)
    assert not reform_is_active(
        parameters, DEFAULT_START_DATE, ".".join(rate), lambda value: value > 1
    )


def test__given_node_path__then_condition_receives_node_at_each_year():
    parameters = _tree(_switch(LATER_YEAR), *IN_EFFECT)

    assert reform_is_active(
        parameters,
        DEFAULT_START_DATE,
        "gov.contrib.demo",
        lambda node: node.in_effect,
    )


def test__given_child_named_after_python_keyword__then_path_reaches_it():
    path = ("gov", "contrib", "states", "or", "in_effect")
    parameters = _tree(_switch(LATER_YEAR), *path)

    assert reform_is_active(parameters, DEFAULT_START_DATE, ".".join(path))


# Each factory that used to read only the start period, with the parameter
# that switches it on and a value that does.
FACTORIES = [
    (
        create_capital_gains_tax_increase_reform,
        "gov.contrib.biden.budget_2025.capital_gains.active",
        True,
    ),
    (
        create_medicare_and_investment_tax_increase_reform,
        "gov.contrib.biden.budget_2025.medicare.rate",
        0.01,
    ),
    (
        create_medicare_and_investment_tax_increase_reform,
        "gov.contrib.biden.budget_2025.net_investment_income.rate",
        0.01,
    ),
    (
        create_boost_middle_class_tax_credit_reform,
        "gov.contrib.harris.lift.middle_class_tax_credit.in_effect",
        True,
    ),
    (
        create_end_child_poverty_act_reform,
        "gov.contrib.congress.tlaib.end_child_poverty_act.in_effect",
        True,
    ),
    (
        create_ctc_older_child_supplement_reform,
        "gov.contrib.ctc.oldest_child_supplement.in_effect",
        True,
    ),
    (create_dc_kccatc_reform, "gov.contrib.dc_kccatc.active", True),
    (
        create_dc_tax_threshold_joint_ratio_reform,
        "gov.contrib.dc_tax_threshold_joint_ratio",
        0.5,
    ),
    (
        create_halve_joint_eitc_phase_out_rate_reform,
        "gov.contrib.joint_eitc.in_effect",
        True,
    ),
    (
        create_harris_capital_gains_reform,
        "gov.contrib.harris.capital_gains.in_effect",
        True,
    ),
    (
        create_middle_class_tax_credit_reform,
        "gov.contrib.harris.lift.middle_class_tax_credit.in_effect",
        True,
    ),
    (
        create_rent_relief_tax_credit_reform,
        "gov.contrib.harris.rent_relief_act.rent_relief_credit.in_effect",
        True,
    ),
    (
        create_adjust_income_limit_by_filing_status_and_eligibility_by_children_reform,
        "gov.contrib.local.nyc.stc.adjust_income_limit_by_filing_status_and_eligibility_by_children",
        True,
    ),
    (
        create_abolish_snap_deductions_reform,
        "gov.contrib.snap.abolish_deductions.in_effect",
        True,
    ),
    (
        create_abolish_snap_net_income_test_reform,
        "gov.contrib.snap.abolish_net_income_test.in_effect",
        True,
    ),
    (
        create_mn_walz_hf1938_repeal_reform,
        "gov.contrib.states.mn.walz.hf1938.repeal",
        True,
    ),
    (
        create_ny_a04038_enhanced_escc_infants_reform,
        "gov.contrib.states.ny.a04038.in_effect",
        True,
    ),
    (
        create_ny_a06774_enhanced_cdcc_reform,
        "gov.contrib.states.ny.a06774.in_effect",
        True,
    ),
    (
        create_ny_s04487_newborn_credit_reform,
        "gov.contrib.states.ny.s04487.in_effect",
        True,
    ),
    (
        create_ny_working_families_tax_credit_reform,
        "gov.contrib.states.ny.wftc.in_effect",
        True,
    ),
    (
        create_or_rebate_state_tax_exempt_reform,
        "gov.contrib.states.or.rebate.state_tax_exempt",
        True,
    ),
    (create_tax_exempt_reform, "gov.contrib.tax_exempt.in_effect", True),
]
FACTORY_IDS = [
    f"{factory.__name__}:{path.rsplit('.', 1)[-1]}" for factory, path, _ in FACTORIES
]


def _parameters_set_from(path, value, year):
    """Parameters with ``path`` set to ``value`` from ``year`` onward only."""
    gov, contrib, top, *rest = path.split(".")
    subtree = getattr(system.parameters.gov.contrib, top).clone()
    subtree.parent = None
    leaf = subtree
    for name in rest:
        leaf = getattr(leaf, name)
    leaf.update(start=f"{year}-01-01", value=value)
    return SimpleNamespace(
        gov=SimpleNamespace(contrib=SimpleNamespace(**{top: subtree}))
    )


@pytest.mark.parametrize("factory, path, value", FACTORIES, ids=FACTORY_IDS)
def test__given_default_parameters__then_factory_returns_none(factory, path, value):
    assert factory(system.parameters, DEFAULT_START_DATE) is None


@pytest.mark.parametrize("factory, path, value", FACTORIES, ids=FACTORY_IDS)
def test__given_reform_on_only_from_a_later_year__then_factory_returns_reform(
    factory, path, value
):
    parameters = _parameters_set_from(path, value, LATER_YEAR)

    result = factory(parameters, DEFAULT_START_DATE)

    assert isinstance(result, type) and issubclass(result, Reform)


@pytest.mark.parametrize("factory, path, value", FACTORIES, ids=FACTORY_IDS)
def test__given_reform_on_only_after_last_checked_year__then_factory_returns_none(
    factory, path, value
):
    parameters = _parameters_set_from(path, value, LAST_CHECKED_YEAR + 1)

    assert factory(parameters, DEFAULT_START_DATE) is None


def test__given_dated_reform_from_a_later_year__then_simulation_installs_it():
    # middle_class_tax_credit exists only in the Harris LIFT reform. Before the
    # factory checked later years, a reform dated from LATER_YEAR was never
    # installed, so the variable was missing even in the years it was on.
    in_effect = "gov.contrib.harris.lift.middle_class_tax_credit.in_effect"
    reform = Reform.from_dict(
        {in_effect: {f"{LATER_YEAR}-01-01.2100-12-31": True}}, country_id="us"
    )
    situation = {
        "people": {"person1": {"age": {LATER_YEAR: 40}}},
        "households": {"household": {"members": ["person1"]}},
    }

    simulation = Simulation(situation=situation, reform=reform)

    assert "middle_class_tax_credit" not in system.variables
    assert "middle_class_tax_credit" in simulation.tax_benefit_system.variables
