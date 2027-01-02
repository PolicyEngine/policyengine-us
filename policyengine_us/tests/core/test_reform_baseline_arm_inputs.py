"""A reform's baseline arm reads the inputs a simulation with no reform reads.

Core builds the arm inside its ``__init__``. The country simulations then move
the aggregates in ``PRE_RESPONSE_INPUTS``, such as ``employment_income`` and
``weekly_hours_worked``, to their pre-response variables and fill
``state_code`` from ``state_code_str``, and a branch keeps none of what its
parent stores later. Before PolicyEngine/policyengine-us#9698 the arm therefore
read 0 from the pre-response variables: under any reform it saw no hours
worked and paid no New York child care subsidy to a family that a simulation
with no reform paid one. Over a dataset the SPM expense moves by the change in
subsidy it reads from that arm, so the gap became a double count.
``system._rebuild_baseline_branch`` now branches the arm again after the
moves. Like core's branch, it drops each holder the reform built in another
entity or with other ``ETERNITY`` storage than the baseline's variable has: a
kept holder hands the arm the reform's input in place of its formula. A
dropped holder takes its inputs with it, so where the caller gave such a
variable an input, the rebuild raises a ``ValueError`` naming the variable
rather than calculate it in place of the input.

Invariants: under a reform that changes nothing, the reform and its baseline
arm compute what a simulation with no reform computes, for every household,
whether a situation or a dataset of raw columns supplies the inputs. Under any
reform, each holder in either arm suits that arm's definition of its variable.
Under a reform that stores a variable apart from baseline policy, an input
given for it at construction, through a dataset or a situation, raises by
name. A branch that subsamples reads an arm built on its own sample, under
baseline policy, even where the caller named one of its calculation branches
"baseline". A subsample that raises before core rebuilds the arm leaves what
the branch held under that name as it was. A simulation that is itself named
"baseline" and has an arm raises when asked to subsample, before it changes
anything.

A snapshot of a dataset simulation, from ``export_source_inputs`` or
``extract_person``, reloads with the dataset's rule for the SPM child care
expense, and a dump of one restores with it. A snapshot or dump without the
dataset mark reloads as a household, and a mark other than true or false
raises. A marked reload reads ``county`` as a household. Over a dataset,
``county`` carries a stored county to other years from inputs only, so a
reform's expense doesn't depend on which year its arm read first. The builders
set the mark a situation carries, true or false, on the simulation they build,
including one they overwrite.

A simulation built from a marked situation, a marked reload among them,
raises under ``reform=``. A builder refuses to overwrite either arm of a
paired simulation when either the simulation or the replacement holds dataset
inputs.
``export_source_inputs`` raises for a reform simulation over a dataset and for
its branches, and its arm exports. An unmarked situation built under a reform exports and reloads
with its overrides on the reform side alone.

Subsampling keeps each arm's own inputs. A failed rebuild leaves both arms
on their original populations. Dataset loading, situation building and
subsampling refuse operations that would change only one arm's population.
The expense formula checks the alignment of the populations before comparing
subsidies. The dump guard rejects a dataset reform before Core creates paths,
including for aliases of Core's function imported before the US hooks, since
Core restores a single arm.
"""

import inspect
import json
from itertools import product

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data import Dataset
from policyengine_core.periods import ETERNITY
from policyengine_core.reforms import Reform
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_core.tools import simulation_dumper
from policyengine_core.variables import Variable

from policyengine_us import Microsimulation, Simulation
from policyengine_us.entities import Person, SPMUnit
from policyengine_us.spm import BEHAVIORAL_RESPONSE_CACHE_ATTR
from policyengine_us.tools.social_security_inputs import (
    export_source_inputs,
    holds_dataset_inputs,
    reload_source_inputs,
)

YEAR = 2026
TOLERANCE = 0.01
# Every state and DC, as state_name reads them.
STATE_FIPS = (
    *(1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23),
    *(24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41),
    *(42, 44, 45, 46, 47, 48, 49, 50, 51, 53, 54, 55, 56),
)
NEW_YORK = 36
# A parent and a child aged 3 in full-time care. Each tuple holds the parent's
# wages, self-employment income, long-term capital gains, weekly hours and
# Social Security retirement benefit, then what the unit paid for care.
FAMILIES = (
    (30_000, 0, 0, 40, 0, 14_000),
    (15_000, 3_000, 1_000, 20, 1_200, 6_000),
)
PRE_RESPONSE = (
    "employment_income_before_lsr",
    "self_employment_income_before_lsr",
    "weekly_hours_worked_before_lsr",
    "long_term_capital_gains_before_response",
)
OUTPUTS = (
    "child_care_subsidies",
    "spm_unit_capped_work_childcare_expenses",
    "social_security",
    "snap",
    "income_tax",
    "spm_unit_net_income",
    "household_net_income",
)


class NoChange(Reform):
    def apply(self):
        pass


class child_care_subsidies(Variable):
    # Stored for all time, where baseline policy calculates it each year.
    value_type = float
    entity = SPMUnit
    label = "Child care subsidies"
    definition_period = ETERNITY


class StoreSubsidiesForAllTime(Reform):
    def apply(self):
        self.update_variable(child_care_subsidies)


def dataset(
    states=STATE_FIPS,
    families=FAMILIES,
    eternal_subsidy=None,
    yearly_subsidies=None,
    weights=None,
    given=None,
    year=YEAR,
):
    """A flat file with one household per state and family. ``yearly_subsidies``
    maps a year to each household's child care subsidy, ``weights`` gives
    each household's weight, and ``given`` maps a variable to each household's
    value in the dataset year."""
    columns = {}

    def add(name, parent, child):
        columns.setdefault(name, []).extend([parent, child])

    for unit, (fips, family) in enumerate(product(states, families)):
        wages, self_employment, gains, hours, retirement, expenses = family
        add("person_id", 2 * unit, 2 * unit + 1)
        for entity in ("household", "tax_unit", "spm_unit", "family"):
            add(f"{entity}_id", unit, unit)
        add("marital_unit_id", 2 * unit, 2 * unit + 1)
        add(f"age__{year}", 30, 3)
        add(f"employment_income__{year}", wages, 0)
        add(f"self_employment_income__{year}", self_employment, 0)
        add(f"long_term_capital_gains__{year}", gains, 0)
        add(f"weekly_hours_worked__{year}", hours, 0)
        add(f"social_security_retirement__{year}", retirement, 0)
        add(f"is_tax_unit_head__{year}", True, False)
        add(f"is_household_head__{year}", True, False)
        add(f"is_tax_unit_dependent__{year}", False, True)
        add(f"childcare_hours_per_day__{year}", 0, 8)
        add(f"childcare_days_per_week__{year}", 0, 5)
        add(f"childcare_attending_days_per_month__{year}", 0, 21)
        add(f"spm_unit_pre_subsidy_childcare_expenses__{year}", expenses, expenses)
        add(f"state_fips__{year}", fips, fips)
        weight = 1 if weights is None else weights[unit]
        add(f"household_weight__{year}", weight, weight)
        if eternal_subsidy is not None:
            add("child_care_subsidies__eternity", eternal_subsidy, eternal_subsidy)
        for subsidy_year, subsidies in (yearly_subsidies or {}).items():
            add(
                f"child_care_subsidies__{subsidy_year}",
                subsidies[unit],
                subsidies[unit],
            )
        for name, given_values in (given or {}).items():
            add(f"{name}__{year}", given_values[unit], given_values[unit])
    return Dataset.from_dataframe(pd.DataFrame(columns), time_period=year)


def situation():
    """The first family in New York, naming its state only through
    state_code_str, with the second family's other income."""
    members = ["parent", "child"]
    return {
        "people": {
            "parent": {
                "age": {YEAR: 30},
                "employment_income": {YEAR: 30_000},
                "self_employment_income": {YEAR: 3_000},
                "long_term_capital_gains": {YEAR: 1_000},
                "weekly_hours_worked": {YEAR: 40},
                "social_security_retirement": {YEAR: 1_200},
                "is_tax_unit_head": {YEAR: True},
                "is_household_head": {YEAR: True},
            },
            "child": {
                "age": {YEAR: 3},
                "childcare_hours_per_day": {YEAR: 8},
                "childcare_days_per_week": {YEAR: 5},
                "childcare_attending_days_per_month": {YEAR: 21},
                "is_tax_unit_dependent": {YEAR: True},
            },
        },
        "tax_units": {"tax_unit": {"members": members}},
        "families": {"family": {"members": members}},
        "marital_units": {
            "parent_marital_unit": {"members": ["parent"]},
            "child_marital_unit": {"members": ["child"]},
        },
        "spm_units": {
            "spm_unit": {
                "members": members,
                "spm_unit_pre_subsidy_childcare_expenses": {YEAR: 14_000},
            }
        },
        "households": {
            "household": {"members": members, "state_code_str": {YEAR: "NY"}}
        },
    }


def value(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def values(simulation):
    return {
        variable: value(simulation, variable) for variable in PRE_RESPONSE + OUTPUTS
    }


def assert_holders_suit_their_variables(simulation):
    """Each holder sits in its variable's entity, with ``ETERNITY`` storage
    exactly when the simulation's own definition of the variable has it."""
    variables = simulation.tax_benefit_system.variables
    for population in simulation.populations.values():
        for name, holder in population._holders.items():
            variable = variables.get(name)
            assert holder.variable is variable, name
            assert variable.entity.key == population.entity.key, name
            assert holder._memory_storage.is_eternal == (
                variable.definition_period == ETERNITY
            ), name


def assert_both_arms_match(plain, reformed):
    arm = reformed.baseline
    assert reformed.branches["baseline"] is arm
    assert arm.parent_branch is reformed
    assert arm.baseline is None
    # The arm owns its policy, which names the arm rather than the one it
    # replaced.
    assert arm.tax_benefit_system is not reformed.tax_benefit_system
    assert arm.tax_benefit_system.simulation is arm
    # No calculation has run yet, so the arm holds only inputs, and no value
    # the reform's policy produced.
    assert arm.drop_computed_arrays() == 0
    for simulation in (reformed, arm):
        assert_holders_suit_their_variables(simulation)
    expected = values(plain)
    for name, simulation in (("reform", reformed), ("baseline arm", arm)):
        for variable, array in values(simulation).items():
            np.testing.assert_allclose(
                array,
                expected[variable],
                atol=TOLERANCE,
                err_msg=f"{name}: {variable}",
            )
    return expected


def test_dataset_arms_match_a_simulation_with_no_reform():
    plain = Microsimulation(dataset=dataset())
    expected = assert_both_arms_match(
        plain, Microsimulation(dataset=dataset(), reform=NoChange)
    )
    states = plain.calculate("state_code", YEAR).values
    assert len(set(states)) == len(STATE_FIPS)
    # The comparison covers households these programs pay, New York's first
    # family among them, which the arm used to pay nothing.
    subsidies = expected["child_care_subsidies"]
    assert (subsidies > 0).sum() >= 10
    assert subsidies[STATE_FIPS.index(NEW_YORK) * len(FAMILIES)] > 0
    assert (expected["social_security"] > 0).any()


def test_situation_arms_match_a_simulation_with_no_reform():
    plain = Simulation(situation=situation())
    reformed = Simulation(situation=situation(), reform=NoChange)
    expected = assert_both_arms_match(plain, reformed)
    assert expected["child_care_subsidies"].sum() > 0
    for simulation in (plain, reformed, reformed.baseline):
        state = simulation.calculate("state_code", YEAR).decode_to_str()
        assert state.tolist() == ["NY"]


SUBSIDY = "child_care_subsidies"
EXPENSE = "spm_unit_capped_work_childcare_expenses"
REFUSAL = f"Baseline policy cannot hold the input given for {SUBSIDY}"


def with_subsidy(subsidy):
    """The situation, with a child care subsidy given on the SPM unit."""
    given = situation()
    given["spm_units"]["spm_unit"][SUBSIDY] = subsidy
    return given


def subsidy_for_all_time_from_a_dataset():
    return Microsimulation(
        dataset=dataset((NEW_YORK,), FAMILIES[:1], eternal_subsidy=500),
        reform=StoreSubsidiesForAllTime,
    )


def subsidy_for_the_year_from_a_dataset():
    return Microsimulation(
        dataset=dataset((NEW_YORK,), FAMILIES[:1], yearly_subsidies={YEAR: [500]}),
        reform=StoreSubsidiesForAllTime,
    )


def subsidy_for_all_time_in_a_situation():
    return Simulation(
        situation=with_subsidy({"ETERNITY": 500}), reform=StoreSubsidiesForAllTime
    )


def subsidy_for_the_year_in_a_situation():
    return Simulation(
        situation=with_subsidy({YEAR: 500}), reform=StoreSubsidiesForAllTime
    )


@pytest.mark.parametrize(
    "build",
    [
        subsidy_for_all_time_from_a_dataset,
        subsidy_for_the_year_from_a_dataset,
        subsidy_for_all_time_in_a_situation,
        subsidy_for_the_year_in_a_situation,
    ],
)
def test_the_arm_refuses_a_subsidy_the_reform_stores_for_all_time(build):
    """New York's first family enters with a $500 subsidy, for all time or for
    2026, under a reform that stores ``child_care_subsidies`` for all time.
    Baseline policy's yearly variable can't use the reform's holder, so the
    arm would drop the input and calculate a subsidy in its place: given for
    2026, S0 would move from the $500 given to what baseline policy pays,
    though the subsidy paid hadn't changed. So construction refuses either
    input, naming the variable. The rebuild at the end of construction
    raises: where core builds the arm, it has already dropped the holder and
    its recorded input."""
    with pytest.raises(ValueError, match=REFUSAL) as refused:
        build()
    assert "_rebuild_baseline_branch" in [entry.name for entry in refused.traceback]


def test_an_input_set_after_construction_is_calculated_after_a_subsample():
    """The stated limit. Both runs read two New York families, and the sample
    keeps the second, the family a plain run pays more than $500. After
    construction the reform gets a $500 subsidy, which it stores for all
    time. Its arm never sees an input set after construction, and the
    sampled baseline keeps its own inputs and calculates the subsidy."""
    families = (FAMILIES[1], FAMILIES[0])
    simulations = [
        Microsimulation(
            dataset=dataset((NEW_YORK,), families, weights=(0, 1)), reform=reform
        )
        for reform in (None, StoreSubsidiesForAllTime)
    ]
    plain, reformed = simulations
    for simulation in (reformed, reformed.baseline):
        assert_holders_suit_their_variables(simulation)
    reformed.set_input(SUBSIDY, YEAR, [500, 500])
    for simulation in simulations:
        simulation.subsample(n=1)
    arm = reformed.baseline
    for simulation in (reformed, arm):
        assert_holders_suit_their_variables(simulation)
        assert simulation.calculate("household_id", YEAR).values.tolist() == [1]
    calculated = value(plain, SUBSIDY)
    assert calculated[0] > 500
    np.testing.assert_allclose(value(arm, SUBSIDY), calculated, atol=TOLERANCE)
    np.testing.assert_allclose(value(reformed, SUBSIDY), [500])


SSTB_INCOME = "sstb_self_employment_income"


class sstb_self_employment_income(Variable):
    # Stored for all time, where baseline policy stores it each year.
    value_type = float
    entity = Person
    label = "SSTB self-employment income"
    definition_period = ETERNITY


class StoreSSTBIncomeForAllTime(Reform):
    def apply(self):
        self.update_variable(sstb_self_employment_income)


def test_the_rebuild_drops_a_holder_the_reform_built_with_no_input():
    """Construction moves ``sstb_self_employment_income`` to its pre-response
    variable, so it asks the reform for that variable's holder even where the
    caller gave no input. Under a reform that stores the variable for all
    time, the reform then holds an empty holder for all time, and the arm
    branched after the moves copies it. With no input recorded, the guard has
    nothing to refuse, so the rebuild's own drop keeps that holder out of the
    arm."""
    reformed = Microsimulation(
        dataset=dataset((NEW_YORK,), FAMILIES[:1]), reform=StoreSSTBIncomeForAllTime
    )
    holder = reformed.populations["person"]._holders.get(SSTB_INCOME)
    assert holder is not None and holder._memory_storage.is_eternal
    assert SSTB_INCOME not in {key[0] for key in reformed._user_input_keys}
    arm = reformed.baseline
    assert SSTB_INCOME not in arm.populations["person"]._holders
    assert_holders_suit_their_variables(arm)


STANDARD_DEDUCTION = Reform.from_dict(
    {"gov.irs.deductions.standard.amount.SINGLE": {"2026-01-01.2100-12-31": 20_000}},
    country_id="us",
)


def two_new_york_earners(reported=500):
    """Two single earners in New York who paid the same amount for care. Only the
    second weighs anything, and each has its own subsidy."""
    columns = {
        "person_id": [0, 1],
        **{f"{entity}_id": [0, 1] for entity in ("household", "tax_unit")},
        **{f"{entity}_id": [0, 1] for entity in ("spm_unit", "family")},
        "marital_unit_id": [0, 1],
        f"age__{YEAR}": [40, 40],
        f"employment_income__{YEAR}": [80_000, 80_000],
        f"is_tax_unit_head__{YEAR}": [True, True],
        f"is_household_head__{YEAR}": [True, True],
        f"state_fips__{YEAR}": [NEW_YORK, NEW_YORK],
        f"household_weight__{YEAR}": [0.0, 1.0],
        f"{SUBSIDY}__{YEAR}": [100.0, 200.0],
        f"spm_unit_pre_subsidy_childcare_expenses__{YEAR}": [reported, reported],
    }
    return Dataset.from_dataframe(pd.DataFrame(columns), time_period=YEAR)


def test_a_subsampled_branch_reads_an_arm_on_its_own_sample():
    """A branch shares its parent's arm, and core rebuilds only the arm a
    simulation holds in ``branches["baseline"]``. So a branch that
    subsampled kept the parent's arm, on both households, and the dataset
    rule, which reads S0 from that arm, raised on the size mismatch. Now the
    branch reads an arm on its own sample and gets the expense a subsample
    of the reform itself gets, $500, while the parent keeps its arm."""
    top = Microsimulation(dataset=two_new_york_earners(), reform=STANDARD_DEDUCTION)
    top.subsample(n=1, seed=0)
    expected = value(top, EXPENSE)
    np.testing.assert_allclose(expected, [500])

    parent = Microsimulation(dataset=two_new_york_earners(), reform=STANDARD_DEDUCTION)
    arm = parent.baseline
    branch = parent.get_branch("trial")
    assert branch.baseline is arm
    branch.subsample(n=1, seed=0)
    own_arm = branch.baseline
    assert own_arm is not arm
    assert own_arm is branch.branches["baseline"]
    assert own_arm.baseline is None
    assert own_arm.tax_benefit_system.simulation is own_arm
    np.testing.assert_allclose(value(own_arm, SUBSIDY), [200])
    np.testing.assert_allclose(value(branch, EXPENSE), expected)

    assert parent.baseline is arm
    assert arm.tax_benefit_system.simulation is arm
    np.testing.assert_allclose(value(arm, SUBSIDY), [100, 200])
    np.testing.assert_allclose(value(parent, EXPENSE), [500, 500])


@pytest.mark.parametrize("branch", [False, True])
def test_subsample_keeps_each_arms_child_care_and_payroll_inputs(branch):
    parent = Simulation(
        dataset=two_new_york_earners(reported=1_000), reform=STANDARD_DEDUCTION
    )
    simulation = parent.get_branch("trial") if branch else parent
    baseline = simulation.baseline
    simulation.set_input(SUBSIDY, YEAR, [500, 600])
    simulation.set_input("fica_pre_tax_contributions", YEAR, [1_000, 1_000])
    payroll_change = "employer_payroll_tax_fixed_employer_cost_change"
    expected_payroll = 1_000 * 0.0765 / 1.0765
    np.testing.assert_allclose(value(simulation, EXPENSE), [600, 600])
    np.testing.assert_allclose(value(simulation, payroll_change), expected_payroll)

    simulation.subsample(n=1, seed=0)

    # The retained family paid 1,000 and gained 600 - 200 in subsidy.
    np.testing.assert_allclose(value(simulation, EXPENSE), [600])
    # The sole member is 40, so the child care input is zero.
    np.testing.assert_allclose(value(simulation, "childcare_expenses"), [0])
    np.testing.assert_allclose(value(simulation, payroll_change), [expected_payroll])
    np.testing.assert_array_equal(value(simulation.baseline, SUBSIDY), [200])
    np.testing.assert_array_equal(value(simulation, SUBSIDY), [600])
    np.testing.assert_array_equal(value(baseline, SUBSIDY), [100, 200])


def test_attached_baseline_refuses_to_subsample():
    simulation = Simulation(
        dataset=two_new_york_earners(reported=1_000), reform=STANDARD_DEDUCTION
    )
    arm = simulation.baseline
    simulation.set_input(SUBSIDY, YEAR, [500, 600])
    baseline_populations = arm.populations

    with pytest.raises(ValueError, match="subsample an attached baseline arm"):
        arm.subsample(n=1, seed=0)

    assert simulation.baseline is arm
    assert arm.populations is baseline_populations
    assert households(simulation) == households(arm) == [0, 1]
    # Both units paid $1,000 and gained $400 in aid (500 - 100 or 600 - 200).
    np.testing.assert_allclose(value(simulation, EXPENSE), [600, 600])


def test_dataset_and_situation_builders_refuse_to_replace_a_paired_population(
    monkeypatch,
):
    source = two_new_york_earners(reported=1_000)
    simulation = Simulation(dataset=source, reform=STANDARD_DEDUCTION)
    arm = simulation.baseline
    simulation.set_input(SUBSIDY, YEAR, [500, 600])
    replacement = Dataset.from_dataframe(
        source.load().iloc[1:].assign(**{f"{SUBSIDY}__{YEAR}": 600}),
        time_period=YEAR,
    )
    # The replacement situation reuses both IDs and their memberships, but
    # pays $50 per unit instead of $100 and $200. Matching IDs alone cannot
    # establish that the two arms still describe the same input population.
    situation_replacement = export_source_inputs(arm)["sources"]
    for unit in situation_replacement["spm_units"].values():
        unit[SUBSIDY] = {str(YEAR): 50}

    for paired in (simulation, arm):
        populations = paired.populations
        with monkeypatch.context() as patch:
            patch.setattr(paired, "dataset", replacement)
            with pytest.raises(ValueError, match="replace the dataset of either arm"):
                paired.build_from_dataset()
        assert paired.populations is populations
        for marked in (True, False):
            situation = json.loads(json.dumps(situation_replacement))
            if marked:
                situation[DATASET_INPUTS] = True
            builder = SimulationBuilder()
            builder.default_period = str(YEAR)
            with pytest.raises(ValueError, match=GUARD_A2):
                builder.build_from_dict(paired.tax_benefit_system, situation, paired)
            assert paired.populations is populations

    assert simulation.baseline is arm
    assert households(simulation) == households(arm) == [0, 1]
    # Both units paid $1,000 and gained $400 in aid (500 - 100 or 600 - 200).
    np.testing.assert_allclose(value(simulation, EXPENSE), [600, 600])
    np.testing.assert_allclose(value(arm, SUBSIDY), [100, 200])


def test_reported_child_care_refuses_misaligned_spm_populations(monkeypatch):
    simulation = Simulation(
        dataset=two_new_york_earners(reported=1_000), reform=STANDARD_DEDUCTION
    )
    arm = simulation.baseline
    arm_spm_unit = arm.populations["spm_unit"]
    simulation.set_input(SUBSIDY, YEAR, [500, 600])

    for population, attribute in (
        (arm_spm_unit, "ids"),
        (arm_spm_unit.members, "ids"),
        (arm_spm_unit, "members_entity_id"),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(population, attribute, getattr(population, attribute)[::-1])
            with pytest.raises(ValueError, match="SPM-unit populations do not match"):
                value(simulation, EXPENSE)


REPEAL = Reform.from_dict(
    {"gov.abolitions.child_care_subsidies": {"2026-01-01.2026-12-31": True}},
    country_id="us",
)
# What a subsample of the reform itself reads under REPEAL, keeping the second
# New York family: S0, and the expense, $6,000 reported plus the $6,000 lost.
SAMPLED_S0 = [6_000]
SAMPLED_EXPENSE = [12_000]


def new_york_families():
    """Both New York families. Only the second weighs anything."""
    return dataset((NEW_YORK,), FAMILIES, weights=(0, 1))


def repeals_the_subsidy(simulation):
    parameters = simulation.tax_benefit_system.parameters(f"{YEAR}-01-01")
    return bool(parameters.gov.abolitions.child_care_subsidies)


def households(simulation):
    return np.asarray(simulation.calculate("household_id", YEAR)).tolist()


def test_a_branch_named_baseline_gives_way_to_the_arm_in_a_subsample():
    """Core rebuilds the arm from ``branches["baseline"]``. So where the
    caller had named one of a branch's calculation branches "baseline", the
    branch's subsample built its new arm from that one, under the reform:
    with the subsidy repealed, S0 read $0 and the expense $6,000. Subsampling
    installs the baseline arm on the branch's sample. The parent keeps its
    arm on both households."""
    top = Microsimulation(dataset=new_york_families(), reform=REPEAL)
    top.subsample(n=1, seed=0)
    assert households(top) == [1]
    np.testing.assert_allclose(value(top, SUBSIDY), [0])
    np.testing.assert_allclose(value(top.baseline, SUBSIDY), SAMPLED_S0)
    np.testing.assert_allclose(value(top, EXPENSE), SAMPLED_EXPENSE)

    parent = Microsimulation(dataset=new_york_families(), reform=REPEAL)
    arm = parent.baseline
    trial = parent.get_branch("trial")
    named = trial.get_branch("baseline")
    assert trial.baseline is arm and named is not arm
    trial.subsample(n=1, seed=0)
    own_arm = trial.baseline
    assert own_arm is trial.branches["baseline"]
    assert own_arm is not arm and own_arm is not named
    assert repeals_the_subsidy(trial) and not repeals_the_subsidy(own_arm)
    assert households(trial) == households(own_arm) == [1]
    np.testing.assert_allclose(value(own_arm, SUBSIDY), SAMPLED_S0)
    np.testing.assert_allclose(value(trial, EXPENSE), SAMPLED_EXPENSE)

    assert parent.baseline is arm
    assert households(arm) == [0, 1]


def test_a_failed_branch_subsample_leaves_the_branch_as_it_found_it():
    """Core's subsample raises before it samples anything when given neither
    ``n`` nor ``frac``. The branch then keeps what it held under "baseline":
    nothing, for a branch that shares its parent's arm, or the calculation
    branch the caller named "baseline", the same object. Each branch still
    shares the parent's arm, and a retry reads what a subsample of the
    reform itself reads."""
    parent = Microsimulation(dataset=new_york_families(), reform=REPEAL)
    arm = parent.baseline
    plain = parent.get_branch("plain")
    trial = parent.get_branch("trial")
    named = trial.get_branch("baseline")
    for branch in (plain, trial):
        with pytest.raises(ValueError, match="Either n or frac must be provided"):
            branch.subsample()
        assert branch.baseline is arm
    assert "baseline" not in plain.branches
    assert trial.branches["baseline"] is named

    for branch in (plain, trial):
        branch.subsample(n=1, seed=0)
        assert branch.baseline is not arm
        assert households(branch) == households(branch.baseline) == [1]
        np.testing.assert_allclose(value(branch.baseline, SUBSIDY), SAMPLED_S0)
        np.testing.assert_allclose(value(branch, EXPENSE), SAMPLED_EXPENSE)
    assert parent.baseline is arm
    assert households(arm) == [0, 1]


def test_failed_subsample_after_rebuild_preserves_both_arms(monkeypatch):
    simulation = Simulation(dataset=new_york_families(), reform=REPEAL)
    arm = simulation.baseline
    build_from_dataset = simulation.build_from_dataset

    def fail_after_rebuild():
        build_from_dataset()
        raise RuntimeError("failed after rebuilding populations")

    with monkeypatch.context() as patch:
        patch.setattr(simulation, "build_from_dataset", fail_after_rebuild)
        with pytest.raises(RuntimeError, match="failed after rebuilding populations"):
            simulation.subsample(n=1, seed=0)

    assert simulation.baseline is simulation.branches["baseline"] is arm
    assert households(simulation) == households(arm) == [0, 1]
    np.testing.assert_allclose(
        value(simulation, EXPENSE), REPEALED_EXPENSE, atol=TOLERANCE
    )
    simulation.subsample(n=1, seed=0)
    assert households(simulation) == households(simulation.baseline) == [1]
    np.testing.assert_allclose(value(simulation, EXPENSE), SAMPLED_EXPENSE)


def test_failed_subsample_during_trace_setup_preserves_baseline_policy(monkeypatch):
    simulation = Simulation(dataset=new_york_families(), reform=REPEAL, trace=True)
    arm = simulation.baseline
    simulation.get_branch("trial")
    branches = simulation.branches
    populations = simulation.populations
    baseline_populations = arm.populations
    policy = arm.tax_benefit_system
    provider = policy.spm_forecast_provider
    parameters = policy.parameters
    measurements = {"2026": "original"}
    setattr(arm, BEHAVIORAL_RESPONSE_CACHE_ATTR, measurements)
    isolate_parameter_tracing = Simulation._isolate_parameter_tracing

    def fail_after_baseline_trace_setup(candidate):
        isolate_parameter_tracing(candidate)
        if candidate is simulation.baseline and candidate is not arm:
            assert candidate.tax_benefit_system is policy
            raise RuntimeError("failed during baseline trace setup")

    with monkeypatch.context() as patch:
        patch.setattr(
            Simulation, "_isolate_parameter_tracing", fail_after_baseline_trace_setup
        )
        with pytest.raises(RuntimeError, match="failed during baseline trace setup"):
            simulation.subsample(n=1, seed=0)

    assert simulation.branches is branches
    assert simulation.baseline is branches["baseline"] is arm
    assert simulation.populations is populations
    assert arm.populations is baseline_populations
    assert policy.simulation is arm
    assert policy.spm_forecast_provider is provider
    assert policy.parameters is parameters
    assert getattr(arm, BEHAVIORAL_RESPONSE_CACHE_ATTR) is measurements
    assert households(simulation) == households(arm) == [0, 1]


NAMED_REFUSAL = 'A simulation named "baseline" with a baseline arm cannot subsample'


def test_a_simulation_named_baseline_with_an_arm_refuses_to_subsample():
    """Core rebuilds the arm with ``get_branch("baseline")``, which returns a
    simulation itself when that is its own name. A branch named "baseline"
    under another branch shares the parent's arm, so its subsample put
    baseline policy on the branch and dropped its arm: the repeal read False
    and the expense $14,000 in place of $27,916.40. Now ``subsample`` raises
    before it changes anything, on that branch, a clone of it, a deeper
    branch of that name and a reform simulation renamed "baseline", and each
    keeps its policy, arm, branches and name."""
    parent = Microsimulation(dataset=new_york_families(), reform=REPEAL)
    arm = parent.baseline
    trial = parent.get_branch("trial")
    named = trial.get_branch("baseline")
    renamed = parent.clone()
    renamed.branch_name = "baseline"
    cases = (
        named,
        named.clone(),
        trial.get_branch("deeper").get_branch("baseline"),
        renamed,
    )
    before = [
        (case.baseline, dict(case.branches), case.tax_benefit_system) for case in cases
    ]
    for case, (own_arm, branches, system) in zip(cases, before):
        assert case.branch_name == "baseline" and own_arm is not None
        with pytest.raises(ValueError, match=NAMED_REFUSAL):
            case.subsample(n=1, seed=0)
        assert case.branch_name == "baseline"
        assert case.baseline is own_arm
        assert case.tax_benefit_system is system
        assert case.branches.keys() == branches.keys()
        assert all(case.branches[key] is branches[key] for key in branches)
        assert repeals_the_subsidy(case)
        assert households(case) == [0, 1]
    assert named.baseline is arm
    np.testing.assert_allclose(value(named, SUBSIDY), [0, 0])
    np.testing.assert_allclose(
        value(named, EXPENSE), [27_916.40, 12_000], atol=TOLERANCE
    )
    np.testing.assert_allclose(value(arm, SUBSIDY), [13_916.40, 6_000], atol=TOLERANCE)
    assert trial.branches["baseline"] is named
    assert parent.baseline is arm
    assert households(arm) == [0, 1]


def test_a_failed_subsample_with_no_arm_raises_core_error():
    """A simulation with no reform has no arm and no "baseline" entry, so
    ``subsample`` hands core no copy and has nothing to put back when core
    raises. Core's own ``ValueError`` reaches the caller, rather than a
    ``KeyError`` from removing an entry that was never there, and the
    simulation still has no arm."""
    simulation = Microsimulation(dataset=new_york_families())
    assert simulation.baseline is None
    assert "baseline" not in simulation.branches
    with pytest.raises(ValueError, match="Either n or frac must be provided"):
        simulation.subsample()
    assert "baseline" not in simulation.branches
    assert simulation.baseline is None


# What both New York families reported paying for care, which baseline policy
# keeps over a dataset; under REPEAL, that plus the subsidy lost, S0, which the
# reform reads from its arm.
REPORTED_EXPENSE = [14_000, 6_000]
REPEALED_EXPENSE = [27_916.40, 12_000]
NEW_YORK_S0 = [13_916.40, 6_000]
DATASET_INPUTS = "_dataset_inputs"
PROVENANCE = "_social_security_input_provenance"
DUMP_MARK_FILE = "dataset_inputs.json"
NOT_TRUE_OR_FALSE = "the mark must be true or false"
GUARD_A = "does not yet take reform="
GUARD_A2 = "does not yet overwrite a simulation that holds a baseline arm"
GUARD_B = "does not yet snapshot a reform simulation"


@pytest.fixture(scope="module")
def new_york_source():
    """Both New York families over a dataset, with no reform. The second
    receives a Social Security benefit, so a snapshot carries the provenance
    envelope beside the dataset mark."""
    return Simulation(dataset=dataset((NEW_YORK,), FAMILIES))


def assert_dataset_reading(simulation, households=slice(None)):
    """The expense a dataset simulation computes: the reported amount with no
    reform, and under REPEAL that plus the subsidy lost, read from an arm
    that keeps the reported amount."""
    reported = REPORTED_EXPENSE[households]
    if simulation.baseline is None:
        np.testing.assert_allclose(value(simulation, EXPENSE), reported, atol=TOLERANCE)
        return
    assert repeals_the_subsidy(simulation)
    np.testing.assert_allclose(value(simulation, SUBSIDY), [0] * len(reported))
    np.testing.assert_allclose(
        value(simulation, EXPENSE), REPEALED_EXPENSE[households], atol=TOLERANCE
    )
    arm = simulation.baseline
    assert not repeals_the_subsidy(arm)
    np.testing.assert_allclose(
        value(arm, SUBSIDY), NEW_YORK_S0[households], atol=TOLERANCE
    )
    np.testing.assert_allclose(value(arm, EXPENSE), reported, atol=TOLERANCE)


def test_a_dataset_snapshot_reloads_with_the_dataset_reading(new_york_source):
    """Over a dataset, the pre-subsidy input reads as what parents paid after
    any subsidy; in a household, as the amount before it. A snapshot used to
    reload as a household, so the first family's expense fell from $14,000
    to $83.60. Now the snapshot carries a mark, and the reload, a branch of
    it and a second snapshot of it keep the dataset reading. The branch is
    taken before the reload calculates anything, so it reads the expense
    itself rather than copying the reload's."""
    payload = export_source_inputs(new_york_source)
    assert_dataset_reading(new_york_source)
    reloaded = reload_source_inputs(payload)
    branch = reloaded.get_branch("trial")
    assert not reloaded.is_over_dataset
    assert_dataset_reading(branch)
    np.testing.assert_allclose(
        value(reloaded, EXPENSE), value(new_york_source, EXPENSE), atol=TOLERANCE
    )
    assert_dataset_reading(reloaded)
    again = export_source_inputs(reloaded)
    assert_dataset_reading(reload_source_inputs(again))
    for snapshot in (payload, again):
        assert snapshot["version"] == 1 and snapshot[DATASET_INPUTS] is True
        assert snapshot[PROVENANCE] is not None


def test_a_dataset_snapshot_reloaded_under_a_reform_raises(new_york_source):
    """A marked snapshot reloads only without a reform."""
    payload = export_source_inputs(new_york_source)
    with pytest.raises(ValueError, match=GUARD_A):
        reload_source_inputs(payload, reform=REPEAL)


@pytest.mark.parametrize("store_start_month", [False, True])
def test_dataset_reload_keeps_an_explicit_unemployment_start_month(store_start_month):
    columns = {
        "person_id": [1],
        "tax_unit_id": [1],
        "spm_unit_id": [1],
        "household_id": [1],
        "family_id": [1],
        "marital_unit_id": [1],
        f"unemployment_compensation_months__{YEAR}": [1],
    }
    if store_start_month:
        columns[f"unemployment_compensation_start_month__{YEAR}"] = [2]
    source = Simulation(
        dataset=Dataset.from_dataframe(pd.DataFrame(columns), time_period=YEAR)
    )
    payload = export_source_inputs(source)
    extracted = source.extract_person(0)
    assert payload[DATASET_INPUTS] is True
    assert extracted[DATASET_INPUTS] is True
    reloaded = reload_source_inputs(payload)
    rebuilt = Simulation(situation=extracted)
    assert source.is_over_dataset
    assert not reloaded.is_over_dataset
    assert not rebuilt.is_over_dataset

    # The legacy dataset hashes 1 to 0x5692161D100B05E5, which leaves a
    # remainder of 1 modulo 12 (February). In a rebuilt household, member 0
    # starts in January. The explicit month 2 gives February in both paths.
    rebuilt_month = 2 if store_start_month else 1
    for simulation, start_month in (
        (source, 2),
        (reloaded, rebuilt_month),
        (rebuilt, rebuilt_month),
    ):
        np.testing.assert_array_equal(simulation.calculate("person_id", YEAR), [1])
        for month in (1, 2):
            receipt = simulation.calculate(
                "is_receiving_unemployment_compensation", f"{YEAR}-{month:02d}"
            )
            np.testing.assert_array_equal(receipt, [month == start_month])


def test_a_reform_over_a_dataset_refuses_export_and_its_arm_exports():
    """The reform side and its branch refuse export. The arm's snapshot
    keeps the dataset reading."""
    source = Simulation(dataset=dataset((NEW_YORK,), FAMILIES), reform=REPEAL)
    assert_dataset_reading(source)
    with pytest.raises(ValueError, match=GUARD_B):
        export_source_inputs(source)
    with pytest.raises(ValueError, match=GUARD_B):
        export_source_inputs(source.get_branch("trial"))
    arm_payload = export_source_inputs(source.baseline)
    assert arm_payload[DATASET_INPUTS] is True
    assert_dataset_reading(reload_source_inputs(arm_payload))


def test_a_dataset_extraction_keeps_the_reading_and_refuses_reform(new_york_source):
    """A dataset extraction reads the expense as the dataset does.
    Extracted and sampled situations raise under ``reform=``."""
    for person, households in ((0, slice(0, 1)), (2, slice(1, 2))):
        extracted = json.loads(json.dumps(new_york_source.extract_person(person)))
        built = Simulation(situation=extracted)
        assert not built.is_over_dataset
        assert_dataset_reading(built, households)
        with pytest.raises(ValueError, match=GUARD_A):
            Simulation(situation=extracted, reform=REPEAL)
        assert extracted[DATASET_INPUTS] is True

    sampled = json.loads(json.dumps(new_york_source.sample_person()))
    with pytest.raises(ValueError, match=GUARD_A):
        Simulation(situation=sampled, reform=REPEAL)


def test_a_hand_built_marked_situation_under_a_reform_raises():
    with pytest.raises(ValueError, match=GUARD_A):
        Simulation(situation={**situation(), DATASET_INPUTS: True}, reform=REPEAL)
    assert Simulation(situation=situation(), reform=REPEAL).baseline is not None


def test_an_unmarked_reform_situation_exports_and_reloads_unmarked():
    source = Simulation(situation=situation(), reform=REPEAL)
    payload = export_source_inputs(source)
    assert DATASET_INPUTS not in payload
    reloaded = reload_source_inputs(payload, reform=REPEAL)
    assert reloaded.baseline is not None
    assert not holds_dataset_inputs(reloaded)
    np.testing.assert_allclose(value(reloaded, EXPENSE), value(source, EXPENSE))


def test_an_unmarked_snapshot_reloads_as_a_household(new_york_source):
    """A version 1 snapshot without the mark, as export wrote before it
    recorded one, reloads as a household: each family's expense nets its
    subsidy, $14,000 less $13,916.40 and $6,000 less $6,000. A snapshot of
    that reload carries no mark either."""
    payload = export_source_inputs(new_york_source)
    del payload[DATASET_INPUTS]
    reloaded = reload_source_inputs(payload)
    np.testing.assert_allclose(value(reloaded, EXPENSE), [83.60, 0], atol=TOLERANCE)
    assert DATASET_INPUTS not in export_source_inputs(reloaded)


def test_a_mark_other_than_true_or_false_raises(new_york_source):
    """The builder and the reload take the mark as true or false. JSON false
    reads as no mark, so the first family's expense nets its subsidy, and
    any other value raises before anything is built."""
    extracted = json.loads(json.dumps(new_york_source.extract_person(0)))
    payload = export_source_inputs(new_york_source)
    for mark in ("true", 1):
        with pytest.raises(ValueError, match=NOT_TRUE_OR_FALSE):
            Simulation(situation={**extracted, DATASET_INPUTS: mark})
        with pytest.raises(ValueError, match=NOT_TRUE_OR_FALSE):
            reload_source_inputs({**payload, DATASET_INPUTS: mark})
    unmarked = (
        Simulation(
            situation=json.loads(json.dumps({**extracted, DATASET_INPUTS: False}))
        ),
        reload_source_inputs(
            json.loads(json.dumps({**payload, DATASET_INPUTS: False}))
        ),
    )
    for simulation in unmarked:
        np.testing.assert_allclose(value(simulation, EXPENSE)[0], 83.60, atol=TOLERANCE)


# The dataset counts $40,000 of the first New York family's income for its
# child care program, where the program's formula counts $30,000, so baseline
# policy pays that family $100 less, and gives it $2,000 of other work
# expenses, W, where the formula gives none.
GIVEN = {"ny_ccap_countable_income": (40_000, 0), "spm_unit_work_expenses": (2_000, 0)}


def test_an_unmarked_reload_sets_overrides_on_the_reform_side_only():
    """Without the mark, the reload sets the overrides on the reform side
    alone, as on main, and its arm calculates both variables."""
    source = Simulation(dataset=dataset((NEW_YORK,), FAMILIES, given=GIVEN))
    payload = export_source_inputs(source)
    del payload[DATASET_INPUTS]
    reloaded = reload_source_inputs(payload, reform=REPEAL)
    np.testing.assert_allclose(value(reloaded, "ny_ccap_countable_income"), [40_000, 0])
    np.testing.assert_allclose(value(reloaded, "spm_unit_work_expenses"), [2_000, 0])
    arm = reloaded.baseline
    np.testing.assert_allclose(value(arm, "ny_ccap_countable_income"), [30_000, 19_200])
    np.testing.assert_allclose(value(arm, "spm_unit_work_expenses"), [0, 0])


def test_a_dump_of_a_dataset_simulation_restores_with_the_dataset_reading(tmp_path):
    """Core's ``restore_simulation`` builds a plain core simulation, which read
    the pre-subsidy input as a household's: the first family's expense fell
    from $14,000 to $83.60. Now the dump holds the mark in ``__entities__``,
    and the restore sets it, so the restored simulation reads the expense,
    and the second family's Social Security benefit, as its source does. A
    dump without the mark file, as earlier dumps are, restores as a
    household, a mark other than true or false raises, and a household
    simulation's dump holds no mark."""
    source = Simulation(dataset=dataset((NEW_YORK,), FAMILIES))
    directory = tmp_path / "dataset"
    simulation_dumper.dump_simulation(source, str(directory))
    system = source.tax_benefit_system
    restored = simulation_dumper.restore_simulation(str(directory), system)
    np.testing.assert_allclose(
        value(restored, EXPENSE), REPORTED_EXPENSE, atol=TOLERANCE
    )
    np.testing.assert_allclose(value(restored, "social_security"), [0, 0, 1_200, 0])
    np.testing.assert_allclose(
        value(source, "social_security"), value(restored, "social_security")
    )
    mark = directory / "__entities__" / DUMP_MARK_FILE
    assert json.loads(mark.read_text()) is True
    mark.unlink()
    unmarked = simulation_dumper.restore_simulation(str(directory), system)
    np.testing.assert_allclose(value(unmarked, EXPENSE), [83.60, 0], atol=TOLERANCE)
    mark.write_text("1")
    with pytest.raises(ValueError, match=NOT_TRUE_OR_FALSE):
        simulation_dumper.restore_simulation(str(directory), system)
    household = tmp_path / "household"
    simulation_dumper.dump_simulation(Simulation(situation=situation()), str(household))
    assert not (household / "__entities__" / DUMP_MARK_FILE).exists()


def test_a_cold_dump_refuses_a_dataset_reform_and_accepts_its_baseline(tmp_path):
    simulation = Simulation(
        dataset=two_new_york_earners(reported=1_000), reform=STANDARD_DEDUCTION
    )
    simulation.set_input(SUBSIDY, YEAR, [500, 600])
    # unwrap follows all compatibility wrappers, including LTSS, to the
    # actual Core function that an import before US acquired.
    alias = inspect.unwrap(simulation_dumper.dump_simulation)
    absent_parent = tmp_path / "absent_parent"
    existing = tmp_path / "existing"
    existing.mkdir()
    sources = (simulation, simulation.get_branch("trial"))
    for dump in (simulation_dumper.dump_simulation, alias):
        for source in sources:
            directory = absent_parent / source.branch_name
            with pytest.raises(
                ValueError, match="does not yet dump a reform simulation"
            ):
                dump(source, str(directory))
            assert not absent_parent.exists()
            with pytest.raises(
                ValueError, match="does not yet dump a reform simulation"
            ):
                dump(source, str(existing))
            assert existing.is_dir() and not list(existing.iterdir())
    np.testing.assert_allclose(value(simulation, EXPENSE), [600, 600])

    arm = simulation.baseline
    for index, dump in enumerate((simulation_dumper.dump_simulation, alias)):
        directory = tmp_path / f"baseline_{index}"
        dump(arm, str(directory))
        restored = simulation_dumper.restore_simulation(
            str(directory), arm.tax_benefit_system
        )
        np.testing.assert_allclose(value(restored, EXPENSE), [1_000, 1_000])


def illinois():
    """A parent earning $30,000 and a child aged 3 in full-time care in
    Illinois, who paid $14,000 for it in 2026, over a dataset that gives the
    family's county, Cook, for 2025 alone. The file's ``dataset`` helper
    gives every column for 2026, so this frame is built by hand."""
    return Dataset.from_dataframe(
        pd.DataFrame(
            {
                "person_id": [0, 1],
                "household_id": [0, 0],
                "family_id": [0, 0],
                "tax_unit_id": [0, 0],
                "spm_unit_id": [0, 0],
                "marital_unit_id": [0, 1],
                f"age__{YEAR}": [30, 3],
                f"employment_income__{YEAR}": [30_000, 0],
                f"weekly_hours_worked__{YEAR}": [40, 0],
                f"is_tax_unit_head__{YEAR}": [True, False],
                f"is_household_head__{YEAR}": [True, False],
                f"is_tax_unit_dependent__{YEAR}": [False, True],
                f"childcare_hours_per_day__{YEAR}": [0, 8],
                f"childcare_days_per_week__{YEAR}": [0, 5],
                f"childcare_attending_days_per_month__{YEAR}": [0, 21],
                f"spm_unit_pre_subsidy_childcare_expenses__{YEAR}": [14_000, 14_000],
                f"state_fips__{YEAR}": [17, 17],
                "county__2025": ["COOK_COUNTY_IL", "COOK_COUNTY_IL"],
                f"household_weight__{YEAR}": [1, 1],
            }
        ),
        time_period=YEAR,
    )


def illinois_by_fips():
    frame = illinois().load().drop(columns="county__2025")
    frame = frame.assign(county_fips__2025="17031", county_fips__2026="17001")
    return Dataset.from_dataframe(frame, time_period=YEAR)


def test_a_dataset_reform_reads_the_same_county_whatever_its_arm_read_first():
    def reading(read_earlier_county):
        simulation = Simulation(dataset=illinois_by_fips(), reform=REPEAL)
        arm = simulation.baseline
        if read_earlier_county:
            arm.calculate("county", YEAR - 1)
        expense = value(simulation, EXPENSE)
        county = arm.calculate("county", YEAR).decode_to_str()[0]
        subsidy = value(arm, SUBSIDY)
        return county, round(float(subsidy[0]), 2), round(float(expense[0]), 2)

    warm = reading(True)
    cold = reading(False)
    assert warm == cold == ("ADAMS_COUNTY_IL", 8_778.0, 22_778.0), (warm, cold)


def test_a_marked_reload_reads_county_as_a_household():
    """The marked reload and extraction read Adams County and keep the
    $14,000 expense the source reads in Cook County."""
    source = Simulation(dataset=illinois())
    payload = export_source_inputs(source)
    extracted = json.loads(json.dumps(source.extract_person(0)))
    assert payload[DATASET_INPUTS] is True
    assert extracted[DATASET_INPUTS] is True

    assert source.calculate("county", YEAR).decode_to_str().tolist() == [
        "COOK_COUNTY_IL"
    ]
    np.testing.assert_allclose(value(source, EXPENSE), [14_000])
    for simulation in (
        reload_source_inputs(payload),
        Simulation(situation=extracted),
    ):
        assert simulation.calculate("county", YEAR).decode_to_str().tolist() == [
            "ADAMS_COUNTY_IL"
        ]
        np.testing.assert_allclose(value(simulation, EXPENSE), [14_000])


def test_a_builder_overwriting_a_marked_simulation_replaces_its_mark():
    """Core's ``build_from_dict`` can overwrite an existing simulation. The
    builders set the mark only from a situation that carried it as true, so
    a marked simulation overwritten with a situation marked false, or with
    no mark, kept it, and read the family's expense as a dataset's, $14,000,
    where a household built from that situation reads $5,222. Now the
    builders set the situation's mark either way, and the outermost call's
    value wins. Nothing calculates before the overwrite."""
    sources = export_source_inputs(Simulation(dataset=illinois()))["sources"]

    def situation(*mark):
        copied = json.loads(json.dumps(sources))
        return {**copied, DATASET_INPUTS: mark[0]} if mark else copied

    def overwrite(existing, replacement):
        builder = SimulationBuilder()
        builder.default_period = str(YEAR)
        builder.build_from_dict(existing.tax_benefit_system, replacement, existing)

    fresh = Simulation(situation=situation())
    np.testing.assert_allclose(value(fresh, EXPENSE), [5_222], atol=TOLERANCE)
    for replacement in (situation(False), situation()):
        existing = Simulation(situation=situation(True))
        assert holds_dataset_inputs(existing)
        overwrite(existing, replacement)
        assert not holds_dataset_inputs(existing)
        np.testing.assert_allclose(value(existing, EXPENSE), [5_222], atol=TOLERANCE)
    existing = Simulation(situation=situation())
    overwrite(existing, situation(True))
    assert holds_dataset_inputs(existing)
    np.testing.assert_allclose(value(existing, EXPENSE), [14_000], atol=TOLERANCE)


def test_a_builder_refuses_to_overwrite_an_arm_with_a_marked_situation():
    sources = export_source_inputs(Simulation(dataset=illinois()))["sources"]

    def illinois_situation(*mark):
        copied = json.loads(json.dumps(sources))
        return {**copied, DATASET_INPUTS: mark[0]} if mark else copied

    def overwrite(existing, replacement):
        builder = SimulationBuilder()
        builder.default_period = str(YEAR)
        builder.build_from_dict(existing.tax_benefit_system, replacement, existing)

    existing = Simulation(situation=illinois_situation(), reform=REPEAL)
    with pytest.raises(ValueError, match=GUARD_A2):
        overwrite(existing, illinois_situation(True))

    control = Simulation(situation=illinois_situation(), reform=REPEAL)
    overwrite(control, illinois_situation())
    assert not holds_dataset_inputs(control)
    assert control.baseline is not None


def test_a_dataset_reform_refuses_a_situation_overwrite():
    simulation = Simulation(dataset=new_york_families(), reform=REPEAL)
    arm = simulation.baseline
    replacement = simulation.extract_person(0)
    builder = SimulationBuilder()
    builder.default_period = str(YEAR)

    for marked in (True, False):
        with pytest.raises(ValueError, match=GUARD_A2):
            builder.build_from_dict(
                simulation.tax_benefit_system,
                {**replacement, DATASET_INPUTS: marked},
                simulation,
            )

    assert simulation.baseline is arm
    assert households(simulation) == households(arm) == [0, 1]
    np.testing.assert_allclose(
        value(simulation, EXPENSE), REPEALED_EXPENSE, atol=TOLERANCE
    )


def test_paired_dc_dataset_adjusts_snap_and_hud_by_the_subsidy_change():
    year = 2024
    simulation = Microsimulation(
        dataset=dataset(
            states=(11,),
            families=((24_000, 0, 0, 40, 0, 20_000),),
            yearly_subsidies={year: [15_876]},
            given={
                "snap_expense_counted_share": [1],
                "spm_unit_work_expenses": [0],
                "spm_unit_head_spouse_earned_cap": [24_000],
                "hud_annual_income": [24_000],
                "hud_countable_earned_income": [24_000],
            },
            year=year,
        ),
        reform=NoChange,
    )
    simulation.set_input(SUBSIDY, year, [17_076])
    assert value(simulation.baseline, SUBSIDY, year) == pytest.approx([15_876])
    assert value(simulation, SUBSIDY, year) == pytest.approx([17_076])
    # The baseline uses the reported 20,000. The reform subtracts only the
    # additional subsidy: 20,000 - (17,076 - 15,876) = 18,800.
    for arm, paid in ((simulation.baseline, 20_000), (simulation, 18_800)):
        assert value(arm, "childcare_expenses", year) == pytest.approx([paid])
        assert value(arm, EXPENSE, year) == pytest.approx([paid])
        # January SNAP uses paid / 12, or 1,666.67 and 1,566.67.
        assert value(arm, "snap_dependent_care_deduction", "2024-01") == pytest.approx(
            [paid / 12], abs=TOLERANCE
        )
        # HUD subtracts the 480 dependent deduction and paid from 24,000.
        # The baseline gives 3,520 and the reform gives 4,720.
        assert value(arm, "hud_adjusted_income", year) == pytest.approx(
            [24_000 - 480 - paid]
        )


def test_paired_reported_care_masks_childless_units_in_a_mixed_population():
    family = (24_000, 0, 0, 40, 0, 5_000)
    source = dataset(
        states=(NEW_YORK,),
        families=(family, family),
        yearly_subsidies={YEAR: [0, 0]},
        given={
            "spm_unit_work_expenses": [0, 0],
            "spm_unit_head_spouse_earned_cap": [24_000, 24_000],
        },
    )
    # Remove the first unit's child, leaving one adult in the first unit
    # and an adult and child in the second.
    frame = source.load().iloc[[0, 2, 3]].copy()
    frame["person_id"] = [0, 1, 2]
    frame["marital_unit_id"] = [0, 1, 2]
    frame[f"age__{YEAR}"] = [40, 40, 3]
    simulation = Simulation(
        dataset=Dataset.from_dataframe(frame, time_period=YEAR), reform=NoChange
    )
    simulation.set_input(SUBSIDY, YEAR, [0, 1_200])
    simulation.set_input("snap_expense_counted_share", f"{YEAR}-01", [1, 1])
    # The first unit's SPM expense preserves its $5,000 report but its shared
    # child care expense is zero. The second unit's expense is 5,000 - 1,200 =
    # 3,800 in both formulas, below the $24,000 earnings cap.
    np.testing.assert_allclose(value(simulation, "childcare_expenses"), [0, 3_800])
    np.testing.assert_allclose(value(simulation, EXPENSE), [5_000, 3_800])
    # No adult-dependent care or proration; SNAP spreads $3,800 over 12
    # months, which gives $316.67 for the second unit and $0 for the first.
    np.testing.assert_allclose(
        value(simulation, "snap_dependent_care_deduction", f"{YEAR}-01"),
        [0, 3_800 / 12],
        atol=TOLERANCE,
    )


@pytest.mark.parametrize(
    "mode, annual, tn_annual, tn_october, january, october",
    [
        # Tennessee rounds each deduction to the nearest dollar.
        # With no effective aid, each bill is 20,000 / 12 = 1,666.67.
        ("neutralize_state", 0, 0, 2_704 / 3, 1_667, 1_667),
        ("neutralize_aggregate", 0, 2_704, 2_704 / 3, 1_667, 1_667),
        # 1,200 of annual aid paid in three months gives October a 400
        # reimbursement. Its deduction is 20,000 / 12 - 400 = 1,266.67.
        ("scale_aggregate", 1_200, 2_704, 2_704 / 3, 1_667, 1_267),
        ("scale_state", 1_200, 1_200, 2_704 / 3, 1_667, 1_267),
        # With no payment schedule, use 1,200 / 12 = 100 of aid per
        # month and deduct 20,000 / 12 - 100 = 1,566.67.
        ("no_schedule", 1_200, 1_200, 0, 1_567, 1_567),
    ],
)
def test_tennessee_snap_respects_effective_annual_subsidies(
    mode, annual, tn_annual, tn_october, january, october
):
    from policyengine_core.periods import YEAR as ANNUAL

    class tn_child_care_subsidies(Variable):
        value_type = float
        entity = SPMUnit
        definition_period = ANNUAL
        label = "Tennessee child care subsidies"

        def formula(spm_unit, period, parameters):
            return np.full(spm_unit.count, 1_200, dtype=float)

    class child_care_subsidies(Variable):
        value_type = float
        entity = SPMUnit
        definition_period = ANNUAL
        label = "Child care subsidies"

        def formula(spm_unit, period, parameters):
            return np.full(spm_unit.count, 1_200, dtype=float)

    class SubsidyReform(Reform):
        def apply(self):
            if mode == "neutralize_state":
                self.neutralize_variable("tn_child_care_subsidies")
            elif mode == "neutralize_aggregate":
                self.neutralize_variable("child_care_subsidies")
            elif mode == "scale_aggregate":
                self.update_variable(child_care_subsidies)
            else:
                self.update_variable(tn_child_care_subsidies)
                if mode == "no_schedule":
                    self.neutralize_variable("tn_ccap")

    year = 2024
    household = situation()
    for entities in household.values():
        for entity in entities.values():
            for name, periods in entity.items():
                if isinstance(periods, dict) and YEAR in periods:
                    entity[name] = {year: periods[YEAR]}
    parent = household["people"]["parent"]
    parent["employment_income"] = {year: 24_000}
    for variable in (
        "self_employment_income",
        "long_term_capital_gains",
        "social_security_retirement",
    ):
        del parent[variable]
    household["households"]["household"]["state_code_str"] = {year: "TN"}
    spm_unit = household["spm_units"]["spm_unit"]
    spm_unit["spm_unit_pre_subsidy_childcare_expenses"] = {year: 20_000}
    spm_unit["snap_expense_counted_share"] = {year: 1}
    simulation = Simulation(situation=household, reform=SubsidyReform)

    # The modeled $208 weekly rate gives 208 * 52 / 12 = 901.33 in
    # October and 2,704 over its three payment months. A reform may change
    # the state or national annual total independently of that schedule.
    assert value(simulation, "tn_ccap", "2024-10") == pytest.approx(
        [tn_october], abs=TOLERANCE
    )
    assert value(simulation, "tn_child_care_subsidies", year) == pytest.approx(
        [tn_annual], abs=TOLERANCE
    )
    assert value(simulation, SUBSIDY, year) == pytest.approx([annual])
    # Net the 20,000 gross annual bill by the effective aggregate subsidy:
    # 20,000 with no aid, or 20,000 - 1,200 = 18,800 with reduced aid.
    assert value(simulation, "childcare_expenses", year) == pytest.approx(
        [20_000 - annual]
    )
    for month, paid in (("2024-01", january), ("2024-10", october)):
        assert value(
            simulation, "snap_dependent_care_deduction", month
        ) == pytest.approx([paid], abs=TOLERANCE)


@pytest.mark.parametrize("reverse", [False, True])
def test_dc_reported_cost_with_entered_subsidies(reverse):
    year = 2024
    # 21 days at $63 for 12 months = $15,876. Swap the entered subsidies:
    # $20,000 + $1,200 = $21,200, below the $24,000 earnings cap.
    # The second family agrees on both sides. Around the $1 threshold,
    # rounding and unknown coverage both leave the change in charges at $0.
    rows = [
        (17_076, 15_876, 21_200.0000),
        (15_876, 15_876, 20_000.0000),
        (15_876, 15_876.99, 19_999.0100),
        (15_876, 15_877, 19_999.0000),
        (15_876, 15_877.01, 19_998.9900),
    ]
    if reverse:
        rows.reverse()
    baseline, reform, expected = zip(*rows)
    count = len(rows)
    simulation = Microsimulation(
        dataset=dataset(
            states=(11,),
            families=((24_000, 0, 0, 40, 0, 20_000),) * count,
            yearly_subsidies={year: baseline},
            given={
                "snap_expense_counted_share": [1] * count,
                "spm_unit_work_expenses": [0] * count,
                "spm_unit_head_spouse_earned_cap": [24_000] * count,
            },
            year=year,
        ),
        reform=NoChange,
    )
    simulation.set_input(SUBSIDY, year, list(reform))
    # October to December: $20,000 / 4 - 3 * 21 * $63 = $1,031.
    # An entry exactly $1 away no longer identifies the covered months.
    absorbed = [1_031.0000, 1_031.0000, 1_031.0000, 0.0000, 0.0000]
    np.testing.assert_allclose(
        value(simulation, "child_care_charges_providers_absorb", year),
        absorbed[::-1] if reverse else absorbed,
        rtol=0,
        atol=0.001,
    )
    for name in ("childcare_expenses", EXPENSE):
        np.testing.assert_array_equal(
            np.rint(value(simulation, name, year) * 100),
            np.rint(np.array(expected) * 100),
        )
    np.testing.assert_allclose(
        value(simulation, "snap_dependent_care_deduction", "2024-01"),
        np.array(expected) / 12,
        rtol=0,
        atol=0.001,
    )


def test_dc_reported_cost_with_calculated_rate_increase():
    year = 2024
    reform = Reform.from_dict(
        {
            "gov.states.dc.dhs.ccsp.reimbursement_rates.DEVELOPING.CHILD_CENTER.PRESCHOOL.FULL_TIME_TRADITIONAL": {
                "2024-01-01.2024-12-31": 64
            }
        },
        country_id="us",
    )
    simulation = Microsimulation(
        dataset=dataset(
            states=(11,),
            families=((24_000, 0, 0, 40, 0, 20_000),),
            given={"snap_expense_counted_share": [1]},
            year=year,
        ),
        reform=reform,
    )
    # $64 instead of $63 adds $21 a month. Under manual section 5.4
    # the center absorbs $21 less in each of October through December.
    # $20,000 - 12 * $21 + 3 * $21 = $19,811.
    assert value(simulation, "dc_ccsp", "2024-10") == pytest.approx([1_344.0000])
    assert value(
        simulation, "snap_dependent_care_deduction", "2024-01"
    ) == pytest.approx([19_811.0000 / 12], abs=0.001)
