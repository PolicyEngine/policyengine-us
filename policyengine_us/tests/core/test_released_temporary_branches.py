"""A branch a formula opens and drops holds no array once the formula has it no more.

Many formulas open a branch, calculate in it and drop it. While a calculation
runs, policyengine-core records every branch created during it and keeps the
records until the outermost calculation returns, so a dropped branch would keep
its copy of the simulation's arrays until then. ``release_branch`` empties it.

The first test checks each formula that does this, while its outermost
calculation is still running. The others check the rules in ``release_branch``
and ``open_temporarily`` on a small household.
"""

import gc
import weakref

import numpy as np
import pytest
from policyengine_core.holders import Holder
from policyengine_core.periods import period
from policyengine_core.populations import Population
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation

import policyengine_us.variables.gov.simulation.behavioral_response_measurements as measurements_module
from policyengine_us import Simulation
from policyengine_us.spm import BEHAVIORAL_RESPONSE_CACHE_ATTR
from policyengine_us.tools.period_branch import (
    get_override_branch,
    release_branch,
    released,
    setting_up_branch,
    temporary_override_branch,
)

YEAR = 2026
AGI = "adjusted_gross_income"
WAGES = "employment_income_before_lsr"

# Attributes that refer to what a branch shares with other simulations.
SHARED = {
    "_current_law",
    "_supplied_current_law",
    "branches",
    "dataset",
    "parent_branch",
    "tax_benefit_system",
    "tracer",
}


def arrays_held(simulation):
    """Where ``simulation`` holds arrays, in its holders or anywhere else."""
    found = []
    waiting = [item for item in vars(simulation).items() if item[0] not in SHARED]
    while waiting:
        name, value = waiting.pop()
        if isinstance(value, np.ndarray):
            found.append(name)
        elif isinstance(value, dict):
            waiting += [(f"{name}[{key}]", held) for key, held in value.items()]
        elif isinstance(value, (list, tuple, set)):
            waiting += [(name, held) for held in value]
        elif isinstance(value, Holder):
            waiting.append((name, value._memory_storage._arrays))
        elif isinstance(value, Population):
            waiting += [
                (f"{name}.{key}", held)
                for key, held in vars(value).items()
                if key not in ("entity", "members", "simulation")
            ]
    return found


@pytest.fixture
def branches_made(monkeypatch):
    """Every branch created, as (the simulation it was made from, name, branch)."""
    made = []
    get_branch = CoreSimulation.get_branch

    def recording(self, name="branch", clone_system=False):
        known = self.branches.get(name)
        branch = get_branch(self, name, clone_system)
        if branch is not known and branch is not self:
            made.append((self, name, branch))
        return branch

    monkeypatch.setattr(CoreSimulation, "get_branch", recording)
    return made


def household(state, people, year=YEAR, **tax_unit):
    def dated(inputs):
        return {
            name: value if isinstance(value, dict) else {str(year): value}
            for name, value in inputs.items()
        }

    members = list(people)
    return {
        "people": {name: dated(inputs) for name, inputs in people.items()},
        "tax_units": {"tax_unit": {"members": members, **dated(tax_unit)}},
        "households": {
            "household": {"members": members, **dated({"state_code": state})}
        },
    }


THREE_GENERATIONS = {
    "grandparent": {"age": 45, "employment_income": 9_000},
    "parent": {"age": 20, "employment_income": 4_000},
    "child": {"age": 2},
}
AGED_COUPLE = {
    "one": {"age": 70, "social_security_retirement": 6_000},
    "other": {"age": 67, "employment_income": 3_000},
}
EMPLOYER_PAYROLL_TAX_IN_INCOME = {
    "gov.contrib.crfb.tax_employer_payroll_tax.in_effect": {
        "2020-01-01.2100-12-31": True
    },
    "gov.contrib.crfb.tax_employer_payroll_tax.percentage": {
        "2020-01-01.2100-12-31": 1.0
    },
}


def ny_filer(year):
    return household(
        "NY",
        {
            "filer": {
                "age": 30,
                "employment_income": 60_000,
                "charitable_cash_donations": 20_000,
            }
        },
        year,
        ny_allowable_college_tuition_expenses=10_000,
    )


# The household, the variable and period calculated, words in the names of the
# branches its formulas drop, and the reform, if any.
FORMULAS = {
    "Medicaid adult group": (
        household("VA", THREE_GENERATIONS),
        "household_net_income",
        YEAR,
        ["medicaid_adult_group_child_coverage"],
        None,
    ),
    "SSI state supplement": (
        household("KS", AGED_COUPLE, 2027),
        "medicaid_enrolled_for_ssi_state_supplement",
        2027,
        ["ssi_state_supplement_medicaid"],
        None,
    ),
    # The formula opens its branch when Medicaid's work requirement counts for
    # someone. In Colorado that takes a review from July in 2027, but not in 2028.
    "Colorado adult financial": (
        household("CO", AGED_COUPLE, 2028),
        "co_adult_financial_medicaid_enrolled",
        2028,
        ["co_adult_financial_medicaid"],
        None,
    ),
    "Illinois SMIB": (
        household(
            "IL",
            {
                "person": {
                    "age": 67,
                    "medicare_quarters_of_coverage": 40,
                    "social_security_retirement": {"2025": 21_360, "2026": 21_948},
                }
            },
        ),
        "il_smib_eligible",
        "2026-01",
        ["il_smib"],
        None,
    ),
    "Missouri TANF": (
        household(
            "MO",
            {
                "grandparent": {"age": 55, "mo_tanf_is_non_parent_caretaker": True},
                "grandchild": {"age": 6},
            },
        ),
        "mo_tanf",
        "2026-01",
        ["mo_tanf_npcr_included", "mo_tanf_npcr_excluded"],
        None,
    ),
    "Virginia parental deeming": (
        household(
            "VA",
            {
                "parent": {"person_id": 1, "age": 40, "employment_income": 20_000},
                "child": {
                    "person_id": 2,
                    "parent_1_id": 1,
                    "age": 9,
                    "is_ssi_disabled": True,
                },
            },
        ),
        "va_medicaid_parent_eligible",
        YEAR,
        ["va_medicaid_parent_coverage"],
        None,
    ),
    "Virginia credit choice": (
        household("VA", {"filer": {"age": 66, "employment_income": 15_000}}),
        "va_income_tax",
        YEAR,
        ["va_claims_eitc", "va_forgoes_eitc"],
        None,
    ),
    "New York itemizing": (
        ny_filer(YEAR),
        "ny_income_tax",
        YEAR,
        ["ny_itemizing", "ny_not_itemizing"],
        None,
    ),
    "New York itemizing before 2018": (
        ny_filer(2017),
        "ny_income_tax",
        2017,
        ["ny_itemizing", "ny_not_itemizing"],
        None,
    ),
    "marginal tax rate": (
        household("TX", {"person": {"age": 40, "employment_income": 30_000}}),
        "marginal_tax_rate",
        YEAR,
        ["mtr_for_adult_1", "mtr_for_adult_2"],
        None,
    ),
    "tax without Social Security": (
        household("TX", AGED_COUPLE),
        "income_tax_without_social_security",
        YEAR,
        ["_tob_no_social_security"],
        None,
    ),
    # The 2022 Medicare premium in itemized medical expenses depends on 2020
    # income, so the itemizing comparison opens for 2020 and then for 2022.
    "tax without Social Security, itemizing in two years": (
        household(
            {"2020": "TX", "2022": "TX"},
            {
                "person": {
                    "age": {"2020": 63, "2022": 65},
                    "employment_income": {"2020": 50_000, "2022": 50_000},
                    "is_medicare_eligible": True,
                    "medicare_part_b_enrolled": True,
                }
            },
            2022,
        ),
        "income_tax_without_social_security",
        2022,
        ["_tob_no_social_security", "itemizing"],
        None,
    ),
    "behavioral response measurements": (
        household("TX", {"person": {"age": 40, "employment_income": 30_000}}),
        "relative_capital_gains_mtr_change",
        YEAR,
        ["baseline_behavioral_response", "behavioral_response_measurement"],
        None,
    ),
    # The second application in the home is worked out in a copy.
    "Oregon child care, two applications": (
        {
            **household(
                "OR",
                {
                    "parent": {"age": 30, "or_erdc_filing_group_id": {"2026-01": 1}},
                    "child": {"age": 3, "or_erdc_filing_group_id": {"2026-01": 1}},
                    "sister": {"age": 28, "or_erdc_filing_group_id": {"2026-01": 2}},
                    "cousin": {"age": 2, "or_erdc_filing_group_id": {"2026-01": 2}},
                },
            ),
            "spm_units": {
                "spm_unit": {"members": ["parent", "child", "sister", "cousin"]}
            },
        },
        "or_erdc",
        "2026-01",
        ["or_erdc_application"],
        None,
    ),
    "employer Social Security tax": (
        household("TX", {"person": {"age": 40, "employment_income": 50_000}}),
        "employer_ss_tax_income_tax_revenue",
        YEAR,
        ["without_employer_ss"],
        EMPLOYER_PAYROLL_TAX_IN_INCOME,
    ),
    "employer Medicare tax": (
        household("TX", {"person": {"age": 40, "employment_income": 50_000}}),
        "employer_medicare_tax_income_tax_revenue",
        YEAR,
        ["without_employer_medicare"],
        EMPLOYER_PAYROLL_TAX_IN_INCOME,
    ),
}


@pytest.mark.parametrize("read_only", [False, True], ids=["plain", "read-only"])
@pytest.mark.parametrize("formula", FORMULAS)
def test_dropped_branches_hold_no_array_while_the_calculation_runs(
    monkeypatch, branches_made, formula, read_only
):
    situation, variable, when, words, changes = FORMULAS[formula]
    reform = Reform.from_dict(changes, country_id="us") if changes else None
    simulation = Simulation(situation=situation, reform=reform)
    if read_only:
        simulation.make_read_only()
    branches_made.clear()
    # Two dropped branches can have the same name, so this is a list.
    held_by = []
    calculate = CoreSimulation._calculate

    def checking(self, name, *args, **kwargs):
        result = calculate(self, name, *args, **kwargs)
        if self is simulation and name == variable:
            # Core still holds the records of this calculation.
            assert simulation._open_frames
            dropped = []
            for parent, branch_name, branch in branches_made:
                if parent in dropped or (
                    parent.branches.get(branch_name) is not branch
                    # A read-only simulation registers no branch, so there the
                    # names tell which ones the formulas drop.
                    and (not parent.read_only or any(w in branch_name for w in words))
                ):
                    dropped.append(branch)
                    held_by.append((branch_name, arrays_held(branch)[:3]))
        return result

    monkeypatch.setattr(CoreSimulation, "_calculate", checking)
    simulation.calculate(variable, when)
    for word in words:
        assert any(word in name for name, _ in held_by), (word, held_by)
    assert [(name, held) for name, held in held_by if held] == []


@pytest.fixture
def simulation():
    return Simulation(
        situation=household("TX", {"person": {"age": 40, "employment_income": 30_000}})
    )


def raised(simulation, name="trial", wages=(50_000,)):
    """A temporary branch of ``simulation`` with ``wages``."""
    return temporary_override_branch(
        simulation, name, period(YEAR), {WAGES: np.array(wages, dtype=float)}
    )


@pytest.mark.parametrize("read_only", [False, True], ids=["plain", "read-only"])
def test_branch_is_removed_and_emptied_after_its_block(simulation, read_only):
    if read_only:
        simulation.make_read_only()
    with raised(simulation) as branch:
        agi = branch.calculate(AGI, YEAR)
        assert arrays_held(branch)
    assert "trial" not in simulation.branches
    assert arrays_held(branch) == []
    # What the block read keeps its value, and the simulation keeps its own.
    assert agi.tolist() == [50_000]
    assert simulation.calculate(AGI, YEAR).tolist() == [30_000]


@pytest.mark.parametrize("read_only", [False, True], ids=["plain", "read-only"])
def test_branch_is_removed_and_emptied_when_its_block_raises(simulation, read_only):
    if read_only:
        simulation.make_read_only()
    with pytest.raises(ZeroDivisionError):
        with raised(simulation) as branch:
            branch.calculate(AGI, YEAR)
            raise ZeroDivisionError
    assert "trial" not in simulation.branches
    assert arrays_held(branch) == []


def test_cores_temporary_branch_is_emptied_when_its_block_raises(simulation):
    with pytest.raises(ZeroDivisionError):
        with released(simulation.temporary_branch("trial")) as branch:
            branch.calculate(AGI, YEAR)
            assert arrays_held(branch)
            raise ZeroDivisionError
    assert "trial" not in simulation.branches
    assert arrays_held(branch) == []


@pytest.mark.parametrize("read_only", [False, True], ids=["plain", "read-only"])
def test_branch_is_removed_and_emptied_when_opening_it_raises(
    simulation, branches_made, read_only
):
    held = simulation.get_branch("trial")
    if read_only:
        simulation.make_read_only()
    with pytest.raises(ValueError):
        with raised(simulation, wages=(1, 2)):
            pass
    assert simulation.branches["trial"] is held
    _, _, opened = branches_made[-1]
    assert opened is not held
    assert arrays_held(opened) == []


@pytest.mark.parametrize("read_only", [False, True], ids=["plain", "read-only"])
@pytest.mark.parametrize("wages", [20_000, 50_000], ids=["other", "same"])
def test_a_branch_already_there_is_put_back_as_it_was(simulation, wages, read_only):
    held = get_override_branch(
        simulation, "trial", period(YEAR), {WAGES: np.array([wages], dtype=float)}
    )
    # An input the block's own branch must not see.
    held.set_input("taxable_interest_income", YEAR, np.array([7.0]))
    assert held.calculate(AGI, YEAR).tolist() == [wages + 7]
    before = sorted(arrays_held(held))
    if read_only:
        simulation.make_read_only()
    with raised(simulation) as branch:
        assert branch is not held
        assert branch.calculate(AGI, YEAR).tolist() == [50_000]
    assert simulation.branches["trial"] is held
    assert sorted(arrays_held(held)) == before
    assert held.calculate(AGI, YEAR).tolist() == [wages + 7]


def test_the_simulation_itself_is_neither_removed_nor_emptied(simulation):
    # In a branch called "trial", core's get_branch("trial") gives that branch.
    own = simulation.get_branch("trial")
    with raised(own) as branch:
        assert branch is own
    assert simulation.branches["trial"] is own
    assert own.calculate(AGI, YEAR).tolist() == [50_000]


def test_another_branch_the_block_puts_under_the_name_stays(simulation):
    other = simulation.get_branch("other")
    with raised(simulation) as branch:
        simulation.branches["trial"] = other
    assert simulation.branches["trial"] is other
    assert other.calculate(AGI, YEAR).tolist() == [30_000]
    assert arrays_held(branch) == []


def test_branches_of_the_branch_are_emptied_but_not_one_it_shares(simulation):
    shared = simulation.get_branch("shared")
    shared.calculate(AGI, YEAR)
    with raised(simulation) as branch:
        child = branch.get_branch("child")
        grandchild = child.get_branch("grandchild")
        for member in (branch, child, grandchild):
            assert member.calculate(AGI, YEAR).tolist() == [50_000]
        branch.branches["shared"] = shared
    for member in (branch, child, grandchild):
        assert arrays_held(member) == []
    assert shared.calculate(AGI, YEAR).tolist() == [30_000]


def test_a_branch_replaced_inside_the_branch_is_emptied_with_it(simulation):
    def comparison(parent, wages, name="comparison"):
        branch = get_override_branch(
            parent, name, period(YEAR), {WAGES: np.array([wages], dtype=float)}
        )
        assert branch.calculate(AGI, YEAR).tolist() == [wages]
        return branch

    kept = [comparison(simulation, wages) for wages in (1_000, 2_000)]
    with raised(simulation) as branch:
        made = [comparison(branch, wages) for wages in (3_000, 4_000)]
        # The first of these was replaced, and here has a branch replaced in it.
        nested = [comparison(made[0], wages, "nested") for wages in (5_000, 6_000)]
        # A formula may still read a branch after another one replaces it.
        assert made[0].calculate(AGI, YEAR).tolist() == [3_000]
    dropped = [branch, *made, *nested]
    assert len({id(member) for member in dropped}) == 5
    for member in dropped:
        assert arrays_held(member) == []
    # The simulation's own branches stay, and so does one it has replaced.
    assert [member.calculate(AGI, YEAR).tolist() for member in kept] == [
        [1_000],
        [2_000],
    ]


def test_an_override_branch_that_cannot_be_set_up_is_not_left_behind(
    simulation, branches_made
):
    with pytest.raises(ValueError):
        get_override_branch(simulation, "trial", period(YEAR), {WAGES: np.ones(2)})
    _, _, opened = branches_made[-1]
    assert "trial" not in simulation.branches
    assert arrays_held(opened) == []


def test_a_baseline_measurement_branch_that_cannot_be_set_up_is_emptied(
    simulation, branches_made, monkeypatch
):
    def failing(branch):
        assert arrays_held(branch)
        raise ZeroDivisionError

    # A read-only simulation never registers the branch, so nothing else finds it.
    simulation.make_read_only()
    monkeypatch.setattr(measurements_module, "drop_inherited_values", failing)
    with pytest.raises(ZeroDivisionError):
        measurements_module._baseline_measurement_branch(simulation)
    _, _, opened = branches_made[-1]
    assert arrays_held(opened) == []


def test_a_set_up_that_fails_empties_no_branch_that_was_there_before(simulation):
    held = simulation.get_branch("trial")
    # Under its own name, the branch itself is what Core returns.
    for parent in (simulation, held):
        with pytest.raises(ZeroDivisionError):
            with setting_up_branch(parent, "trial") as branch:
                assert branch is held
                raise ZeroDivisionError
    assert simulation.branches["trial"] is held
    assert held.calculate(AGI, YEAR).tolist() == [30_000]


def test_the_current_law_copy_the_branch_shares_is_kept():
    simulation = Simulation(
        situation=household("TX", {"person": {"age": 40, "employment_income": 30_000}}),
        reform=Reform.from_dict(
            {"gov.irs.deductions.standard.amount.SINGLE": {f"{YEAR}-01-01": 0}},
            country_id="us",
        ),
    )
    with raised(simulation) as branch:
        current_law = branch.baseline
        tax = current_law.calculate("income_tax", YEAR).copy()
        branch.calculate("income_tax", YEAR)
    assert simulation.baseline is current_law
    assert arrays_held(current_law)
    np.testing.assert_array_equal(current_law.calculate("income_tax", YEAR), tax)


@pytest.mark.parametrize("where", ["branch", "child"])
def test_nothing_is_emptied_while_a_calculation_runs_in_it(
    monkeypatch, simulation, where
):
    calculate = CoreSimulation._calculate
    with raised(simulation) as branch:
        running = {"branch": branch, "child": branch.get_branch("child")}[where]

        def releasing(self, *args, **kwargs):
            if self is running:
                release_branch(branch)
            return calculate(self, *args, **kwargs)

        monkeypatch.setattr(CoreSimulation, "_calculate", releasing)
        assert running.calculate(AGI, YEAR).tolist() == [50_000]
        assert arrays_held(branch)
        assert arrays_held(running)
    assert arrays_held(running) == []


def test_arrays_kept_outside_the_holders_are_dropped(simulation):
    values = np.ones(1)
    simulation.__dict__[BEHAVIORAL_RESPONSE_CACHE_ATTR] = {"2026": {"rate": values}}
    simulation._ltss_explicit_companion_override_masks = {"age": values}
    with raised(simulation) as branch:
        branch._ltss_csra_resolved_cache = {"key": (0, None, values)}
        names = " ".join(arrays_held(branch))
        for name in (
            BEHAVIORAL_RESPONSE_CACHE_ATTR,
            "_ltss_explicit_companion_override_masks",
            "_ltss_csra_resolved_cache",
            "branch_overrides",
        ):
            assert name in names
    assert arrays_held(branch) == []


def test_memory_is_given_back_without_the_garbage_collector(simulation):
    def calculated(branch):
        branch.calculate(AGI, YEAR)
        storage = branch.get_holder(AGI)._memory_storage._arrays
        return [weakref.ref(array) for array in storage.values()]

    collecting = gc.isenabled()
    gc.disable()
    try:
        with raised(simulation) as branch:
            person = branch.person
            arrays = calculated(branch)
            assert arrays and all(array() is not None for array in arrays)
        assert all(array() is None for array in arrays)
        # Nor does a population the block kept hold any.
        assert person.simulation is branch
        assert not person._holders
    finally:
        if collecting:
            gc.enable()


def test_the_branchs_own_copy_of_the_system_is_dropped(simulation):
    with released(simulation.temporary_branch("trial", clone_system=True)) as branch:
        system = weakref.ref(branch.tax_benefit_system)
        assert system() is not simulation.tax_benefit_system
        branch.calculate(AGI, YEAR)
    gc.collect()
    # The branch itself is still referred to, as core's records do.
    assert branch.parent_branch is simulation
    assert system() is None


def test_what_core_compares_in_its_records_stays(simulation):
    names = ("branch_name", "parent_branch", "branches", "_input_epoch", "_inputs_set")
    with raised(simulation) as branch:
        branch.get_branch("child")
        branch.calculate(AGI, YEAR)
        before = {name: getattr(branch, name) for name in names}
        before["branches"] = dict(branch.branches)
    assert {name: getattr(branch, name) for name in names} == before
