"""The data-year projection under the benefit levers, on household situations.

A projected record's benefit and each lever the switch supports describe the
same record. With the switch on, a lever set equal to current law leaves
every projected amount unchanged; the COLA means test, which dates COLAs
from a receipt date a projected record does not have, raises; so does a
COLA reform whose means-test switch has no value, which the lever reads at
each payment year; so does a fractional age on a projected record, whose cohort the levers read from its
age as stored, and a scoring year before 2001; and a reform of the full
retirement age reaches a cohort past its claim date. Each reform has a
system of its own: the switch alone and the switch with the means test are
derived once for the module and frozen out of the cycle collector with the
base system, and every other case derives its own, which is collected after
it.
"""

import gc

import numpy as np
import pytest

from policyengine_us.tools.social_security.data_year_projection import (
    Stage1InputError,
)

SWITCH = "gov.simulation.project_reported_social_security_retirement"
PREFIX = "social_security_retirement"
DATA_YEAR = f"{PREFIX}_data_year"
AMOUNT = f"{PREFIX}_data_year_reported"
AGE = f"{PREFIX}_data_year_age"
COLA = "gov.contrib.ssa.benefit_levers.cola"
SOCIAL_SECURITY = "gov.ssa.social_security"
ON = "2024-01-01.2100-12-31"
FROM_2027 = "2027-01-01.2100-12-31"


def system_with(reform):
    from policyengine_core.reforms import Reform
    from policyengine_us.system import CountryTaxBenefitSystem, system

    reform = Reform.from_dict(reform, country_id="us")
    if system.can_derive_reform_systems():
        return system.derive_reform_system(reform)
    return CountryTaxBenefitSystem(reform=reform)


def retirement(system, people, year=2029):
    """Each person's retirement amount, one household."""
    from policyengine_us import Simulation

    names = [f"p{i}" for i in range(len(people))]
    simulation = Simulation(
        situation={
            "people": dict(zip(names, people)),
            "households": {"h": {"members": names}},
        },
        tax_benefit_system=system,
    )
    return np.asarray(simulation.calculate(PREFIX, year))


@pytest.fixture(scope="module")
def switched():
    return system_with({SWITCH: {ON: True}})


@pytest.fixture(scope="module")
def means_tested():
    return system_with({SWITCH: {ON: True}, **MEANS_TEST})


@pytest.fixture(scope="module", autouse=True)
def frozen_systems(switched, means_tested):
    """Freeze what the module keeps and run the collector only where a case
    collects and after each case, so a collection walks only the objects a
    case made, not every parameter of every system."""
    enabled = gc.isenabled()
    gc.collect()
    gc.freeze()
    gc.disable()
    yield
    gc.unfreeze()
    if enabled:
        gc.enable()


@pytest.fixture(autouse=True)
def release():
    """Collect what each case made, its own system included, once it ends."""
    yield
    gc.collect()


def reported_in_2024(**fields):
    """A record reported at $20,000 in 2024 and scored in 2029."""
    fields = {DATA_YEAR: 2024, AMOUNT: 20_000, **fields}
    return {name: {2029: value} for name, value in fields.items()}


# The households of social_security_retirement_projected.yaml whose ages are
# held fixed from 2024, and two whose ages advance, with the amounts its
# independent calculation gives.
HOUSEHOLDS = {
    "age 62": (dict(age=62), 24_544.56),
    "age 63": (dict(age=63), 24_684.88),
    "age 64": (dict(age=64), 24_465.03),
    "age 66": (dict(age=66), 23_156.73),
    "age 67": (dict(age=67), 23_737.71),
    "age 70": (dict(age=70), 24_613.62),
    "age 75": (dict(age=75), 24_041.27),
    "age 78": (dict(age=78), 22_840.93),
    "age 85": (dict(age=85), 23_581.19),
    "age 67, 62 in 2024": (dict(age=67, **{AGE: 62}), 22_893.19),
    "age 75, 70 in 2024": (dict(age=75, **{AGE: 70}), 22_893.19),
}
PEOPLE = [reported_in_2024(**fields) for fields, _ in HOUSEHOLDS.values()]

# Each lever the switch supports, set equal to current law. The COLA lever
# reads its policy at each payment year's January 1; its baseline rates for
# the payments of 2027, 2028 and 2029 are 3.6, 2.5 and 2.3 percent.
NEUTRAL = {
    "alternative rate equal to the baseline rate": {
        f"{COLA}.alternative_rate": {
            "2027-01-01.2027-12-31": 0.036,
            "2028-01-01.2028-12-31": 0.025,
            "2029-01-01.2029-12-31": 0.023,
        },
        f"{COLA}.start_year": {FROM_2027: 2027},
    },
    # Withholding on makes the lever run; it applies a change of 0 from 2027.
    "pp change 0 with the lever on": {
        f"{COLA}.pp_change": {FROM_2027: 0},
        f"{COLA}.start_year": {FROM_2027: 2027},
        f"{COLA}.withholding_enabled": {FROM_2027: True},
    },
    "withholding on with nothing withheld": {
        f"{COLA}.withholding_enabled": {FROM_2027: True},
    },
    "the PIA formula reform on at current law": {
        "gov.contrib.ssa.pia.in_effect": {FROM_2027: True},
    },
    "the full retirement age and credits at current law": {
        f"{SOCIAL_SECURITY}.full_retirement_age_by_birth_year[11].amount": {
            FROM_2027: 802
        },
        f"{SOCIAL_SECURITY}.full_retirement_age_by_birth_year[12].amount": {
            FROM_2027: 804
        },
        f"{SOCIAL_SECURITY}.retirement_age_adjustment.delayed_retirement"
        ".credit_rates[11].amount": {FROM_2027: 0.08},
    },
    "payable share 1": {
        "gov.contrib.ssa.benefit_levers.payable.share": {FROM_2027: 1},
    },
    "across-the-board factor 1": {
        "gov.contrib.ssa.benefit_levers.across_the_board.rate": {FROM_2027: 0},
        "gov.contrib.ssa.benefit_levers.across_the_board.start_year": {FROM_2027: 2027},
    },
}


@pytest.fixture(scope="module")
def current_law(switched):
    return retirement(switched, PEOPLE)


def test_the_projection_pays_the_household_amounts(current_law):
    expected = [amount for _, amount in HOUSEHOLDS.values()]
    assert list(current_law) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("lever", NEUTRAL)
def test_a_lever_equal_to_current_law_leaves_every_projected_amount(current_law, lever):
    paid = retirement(system_with({SWITCH: {ON: True}, **NEUTRAL[lever]}), PEOPLE)
    np.testing.assert_array_equal(paid, current_law)


@pytest.mark.parametrize(
    "series,period,value,expected",
    [
        (
            "calibration.gov.ssa.social_security.average_monthly_benefit.retired_workers",
            "2023-01-01.2023-12-31",
            2_000,
            20_000 * 2_313 / 2_000,
        ),
        (
            "calibration.gov.cbo.oasdi.oasi.average_monthly_benefit.retired_workers",
            "2028-01-01.2028-12-31",
            2_500,
            20_000 * 2_500 / 1_905.31,
        ),
    ],
    ids=["ssa", "cbo"],
)
def test_growth_uses_the_reformed_average(switched, series, period, value, expected):
    people = [reported_in_2024(age=61)]
    before = retirement(switched, people)[0]
    assert before == pytest.approx(20_000 * 2_313 / 1_905.31, abs=0.01)
    reform = {SWITCH: {ON: True}, series: {period: value}}
    after = retirement(system_with(reform), people)[0]
    assert after == pytest.approx(expected, abs=0.01)
    assert after != before


@pytest.mark.parametrize(
    "series,period,value,december",
    [
        (
            "calibration.gov.ssa.social_security.average_monthly_benefit.retired_workers",
            "2023-01-01.2023-12-31",
            0,
            2023,
        ),
        (
            "calibration.gov.cbo.oasdi.oasi.average_monthly_benefit.retired_workers",
            "2028-01-01.2028-12-31",
            -2_500,
            2028,
        ),
    ],
    ids=["ssa zero", "cbo negative"],
)
def test_growth_refuses_an_average_that_is_not_positive(
    series, period, value, december
):
    """A zero average would divide by zero and a negative one would pay a
    negative benefit."""
    reform = {SWITCH: {ON: True}, series: {period: value}}
    with pytest.raises(ValueError, match=f"December {december}"):
        retirement(system_with(reform), [reported_in_2024(age=61)])


def test_a_grown_record_skips_pia_inference(switched):
    """Both records are 66 in t. Only the first has an amount from age 61
    in d. The second takes the reported route under the same PIA reform."""
    from policyengine_us import Simulation

    reform = {
        SWITCH: {ON: True},
        "gov.contrib.ssa.pia.in_effect": {ON: True},
        "gov.contrib.ssa.pia.factors.first": {ON: 0.95},
        "gov.contrib.ssa.benefit_levers.pia_ratio.claiming_scenario": {ON: ["age_62"]},
    }
    public = {f"{PREFIX}_reported": 26_390.27, AGE: 61}
    grown = reported_in_2024(age=66, **public)
    reported = reported_in_2024(age=66, **public, **{AMOUNT: 0})
    simulation = Simulation(
        situation={
            "people": {"p": grown, "q": reported},
            "households": {"h": {"members": ["p", "q"]}},
        },
        tax_benefit_system=system_with(reform),
    )
    factors = simulation.calculate(f"{PREFIX}_pia_ratio_factor", 2029)
    assert factors[0] == 1
    assert factors[1] > 1
    paid = simulation.calculate(PREFIX, 2029)
    assert paid[0] == pytest.approx(retirement(switched, [grown])[0], abs=0.01)
    assert paid[1] == pytest.approx(26_390.27 * factors[1], abs=0.01)


def test_a_grown_record_runs_no_pia_inference():
    """$0.01 a year, read as claimed at 62 by a record eligible in 2025,
    infers a monthly PIA of $0.001 in 2029 (0.01 / (12 x 0.70 x 1.1167, the
    COLAs from December 2025 through December 2028)), which rounds down to
    zero. Under an active PIA reform the lever cannot form a ratio and
    raises, as the record on the reported route shows. The grown record with
    the same public amount pays, so the lever never ran for it."""
    from policyengine_us import Simulation

    system = system_with(
        {
            SWITCH: {ON: True},
            "gov.contrib.ssa.pia.in_effect": {ON: True},
            "gov.contrib.ssa.pia.factors.first": {ON: 0.95},
            "gov.contrib.ssa.benefit_levers.pia_ratio.claiming_scenario": {
                ON: ["age_62"]
            },
        }
    )
    public = {f"{PREFIX}_reported": 0.01, AGE: 61}

    def simulate(person):
        return Simulation(
            situation={
                "people": {"p": person},
                "households": {"h": {"members": ["p"]}},
            },
            tax_benefit_system=system,
        )

    reported = simulate(reported_in_2024(age=66, **public, **{AMOUNT: 0}))
    with pytest.raises(ValueError, match="baseline PIA must be positive"):
        reported.calculate(f"{PREFIX}_pia_ratio_factor", 2029)
    grown = simulate(reported_in_2024(age=66, **public))
    assert grown.calculate(f"{PREFIX}_pia_ratio_factor", 2029)[0] == 1
    assert grown.calculate(PREFIX, 2029)[0] == pytest.approx(
        20_000 * 2_313 / 1_905.31, abs=0.01
    )


def test_growth_skips_a_stored_pia_factor_and_keeps_the_payable_share():
    """A stored factor of 2 does not reach the grown amount. The payable
    share does."""
    reform = {
        SWITCH: {ON: True},
        "gov.contrib.ssa.benefit_levers.payable.share": {ON: 0.8},
    }
    person = reported_in_2024(age=61, social_security_retirement_pia_ratio_factor=2)
    paid = retirement(system_with(reform), [person])
    assert list(paid) == pytest.approx([20_000 * 2_313 / 1_905.31 * 0.8], abs=0.01)


def test_a_scoring_year_before_2001_raises_under_a_cola_lever():
    """Reported at $20,000 in 1999 at age 70 and scored in 2000 at 71, with
    the alternative COLA set to 0% from payment year 2000. The projection
    values the December 1999 COLA at the 2.4 percent first paid, the lever
    at the corrected 2.5 percent, so it paid $19,980.49 for a record whose
    1999 amount, without that COLA, is $20,000."""
    system = system_with(
        {
            SWITCH: {"2000-01-01.2100-12-31": True},
            f"{COLA}.alternative_rate": {"1990-01-01.2100-12-31": 0},
            f"{COLA}.start_year": {"1990-01-01.2100-12-31": 2000},
        }
    )
    person = {
        "age": {2000: 71},
        DATA_YEAR: {2000: 1999},
        AMOUNT: {2000: 20_000},
        AGE: {2000: 70},
    }
    with pytest.raises(Stage1InputError, match="scoring year from 2001"):
        retirement(system, [person], 2000)


# The means test on, from its default December 2026, for cohorts reaching 62
# from 2027, and withholding whatever the income.
MEANS_TEST = {
    f"{COLA}.means_test.enabled": {"2020-01-01.2100-12-31": True},
    f"{COLA}.means_test.first_eligible_year": {"2020-01-01.2100-12-31": 2027},
    f"{COLA}.means_test.income_sensitivity": {"2020-01-01.2100-12-31": 2},
}


@pytest.mark.parametrize(
    "means_test, match",
    [(True, "means test"), (False, "whole-number age")],
    ids=["with the means test", "without it"],
)
def test_a_fractional_age_on_a_projected_record_raises(
    means_test, match, switched, means_tested
):
    """Aged 64.5 in 2029 and reported at $20,000 in 2024. The projection
    reads the cohort reaching 62 in 2027 from the whole-year age; the means
    test read 2026.5 from the age as stored and withheld nothing, paying
    $24,465.03, where applying it to the projected cohort gives $23,331.69."""
    system = means_tested if means_test else switched
    with pytest.raises(Stage1InputError, match=match):
        retirement(system, [reported_in_2024(age=64.5)])


def test_a_fractional_age_on_a_person_the_projection_does_not_project_runs(
    switched,
):
    paid = retirement(
        switched,
        [reported_in_2024(age=70), {"age": {2029: 0.5}}],
    )
    assert list(paid) == pytest.approx([24_613.62, 0], abs=0.01)


def test_the_means_test_raises_where_it_is_on_by_the_scoring_year(means_tested):
    """Aged 64 in 2029 and reported at $20,000 in 2024, a record is projected
    in the cohort reaching 62 in 2027 and, by the projection's claiming
    convention, claims at 64, in 2029. The means test, with no receipt date,
    read it as in payment and withheld the COLAs paid in 2028 and 2029,
    paying $23,331.69, the projection's $24,465.03 without those two."""
    with pytest.raises(Stage1InputError, match="means test"):
        retirement(means_tested, [reported_in_2024(age=64)])


def test_a_means_test_on_only_after_the_scoring_year_runs():
    reform = {
        SWITCH: {ON: True},
        **MEANS_TEST,
        f"{COLA}.means_test.enabled": {"2031-01-01.2100-12-31": True},
    }
    paid = retirement(system_with(reform), [reported_in_2024(age=64)])
    assert list(paid) == pytest.approx([24_465.03], abs=0.01)


# A 3 percent COLA for the payments of 2027 on (start_year defaults to 9999),
# and a means-test switch with no value from 2027. The lever reads that switch
# at each payment year once it adjusts a COLA; core raises where it has no
# value, with the switch off as on main.
COLA_FROM_2027 = {
    f"{COLA}.alternative_rate": {FROM_2027: 0.03},
    f"{COLA}.start_year": {FROM_2027: 2027},
}
NO_SWITCH_VALUE = {f"{COLA}.means_test.enabled": {FROM_2027: None}}
# Aged 70 in 2029 on the reported route.
PUBLIC_70 = {"age": {2029: 70}, f"{PREFIX}_reported": {2029: 26_390.27}}


def without_means_test_switch(reform=None):
    """A system of its own, whose COLA lever has no means-test switch. It is
    derived with its own copy of the parameter tree, so the deletion reaches
    no other system; with no reform, from an empty one."""
    system = system_with(reform or {})
    node = system.parameters.gov.contrib.ssa.benefit_levers.cola.means_test
    del node.children["enabled"]
    delattr(node, "enabled")
    system._parameters_at_instant_cache = {}
    return system


def test_a_cola_reform_with_the_means_test_switch_set_pays():
    """The control: a COLA of 3 percent in place of those paid from 2027."""
    paid = retirement(
        system_with({SWITCH: {ON: True}, **COLA_FROM_2027}),
        [reported_in_2024(age=70)],
    )
    assert list(paid) == pytest.approx([24_758.70], abs=0.01)


@pytest.mark.parametrize("missing", [False, True], ids=["no value from 2027", "none"])
def test_a_cola_reform_raises_where_the_means_test_switch_has_no_value(missing):
    """The contract passed it, then the lever raised reading the switch."""
    reform = {SWITCH: {ON: True}, **COLA_FROM_2027}
    system = (
        without_means_test_switch(reform)
        if missing
        else system_with({**reform, **NO_SWITCH_VALUE})
    )
    with pytest.raises(Stage1InputError, match="means-test switch"):
        retirement(system, [reported_in_2024(age=70)])


def test_without_a_cola_reform_the_means_test_switch_is_not_checked():
    """With no value from 2027, the lever adjusts no COLA and never reads the
    switch at a payment year, so the record is paid. With no switch at all,
    the contract accepts the tree and the lever raises reading the switch's
    history, as it does with the switch off."""
    from policyengine_core.errors import ParameterNotFoundError

    paid = retirement(
        system_with({SWITCH: {ON: True}, **NO_SWITCH_VALUE}),
        [reported_in_2024(age=70)],
    )
    assert list(paid) == pytest.approx([24_613.62], abs=0.01)
    errors = []
    for system, person in (
        (without_means_test_switch({SWITCH: {ON: True}}), reported_in_2024(age=70)),
        (without_means_test_switch(), PUBLIC_70),
    ):
        with pytest.raises((AttributeError, ParameterNotFoundError)) as error:
            retirement(system, [person])
        errors.append(type(error.value))
        del system
        gc.collect()
    assert errors[0] is errors[1]


def test_with_the_switch_off_a_cola_reform_without_a_means_test_value_raises():
    """As on main, whose lever reads the switch at each payment year."""
    from policyengine_core.errors import ParameterNotFoundError

    with pytest.raises(ParameterNotFoundError):
        retirement(system_with({**COLA_FROM_2027, **NO_SWITCH_VALUE}), [PUBLIC_70])


def test_a_full_retirement_age_reform_reaches_a_cohort_past_its_claim_date():
    """Aged 70 in 2029 with its age fixed from 2024, a record is projected in
    the 1959 cohort and claims at that cohort's statutory full retirement
    age, 66 and 10 months, before 2027. The forward factor reads the full
    retirement age at t by cohort, so raising the 1959 cohort's to 68 from
    2027 puts that past claim 14 months early: a factor of 1 - 14/180 of
    the current-law amount, $24,613.62 to the cent, paying $22,699.22."""
    reform = {
        SWITCH: {ON: True},
        f"{SOCIAL_SECURITY}.full_retirement_age_by_birth_year[11].amount": {
            FROM_2027: 816
        },
    }
    paid = retirement(system_with(reform), [reported_in_2024(age=70)])
    assert list(paid) == pytest.approx([22_699.22], abs=0.01)


# Every lever the switch supports, on together, each at current law.
ALL_LEVERS = {
    name: value
    for lever in NEUTRAL.values()
    for name, value in lever.items()
    if not name.endswith("alternative_rate")
}


def test_every_variable_a_projected_row_reads_is_checked_or_absent():
    """With every supported lever on, each variable the retirement amount of
    a projected record reads is read by a contract row, replaced on
    projected rows (the PIA-ratio factor), or on the absent list, so no
    stored value of any other reaches the record."""
    from policyengine_us import Simulation
    from policyengine_us.tools.social_security.data_year_projection import (
        ABSENT,
        MARKER,
        REPORTED,
    )

    read = {"age", DATA_YEAR, AMOUNT, AGE, MARKER, *REPORTED}
    replaced = {f"{PREFIX}_pia_ratio_factor"}
    simulation = Simulation(
        situation={
            "people": {"p": reported_in_2024(age=70)},
            "households": {"h": {"members": ["p"]}},
        },
        tax_benefit_system=system_with({SWITCH: {ON: True}, **ALL_LEVERS}),
    )
    simulation.trace = True
    try:
        paid = simulation.calculate(PREFIX, 2029)
        names = {node.name for node in simulation.tracer.browse_trace()}
    finally:
        del simulation
        gc.collect()
    assert list(paid) == pytest.approx([24_613.62], abs=0.01)
    assert "social_security_retirement_cola_withheld" in names
    unlisted = names - read - replaced - set(ABSENT)
    assert not unlisted, sorted(unlisted)
