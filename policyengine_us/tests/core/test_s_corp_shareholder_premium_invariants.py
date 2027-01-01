"""Invariants for the premiums an S corporation pays for a shareholder.

Notice 2008-1 puts the premiums of a more-than-2% shareholder in Form W-2 box 1
but not in boxes 3 and 5 when section 3121(a)(2)(B) applies. The YAML cases in
gov/irs/payroll/payroll_tax_gross_wages.yaml pin hand-computed amounts. A YAML
case can't compare one person's output with another's, so this file compares
twins: each drawn worker enters one vectorized simulation without the premiums
and again with them, alone in a tax unit and a household. For every worker:

1. Box 1: employment income, income tax wages and adjusted gross income are the
   same for both twins, and income tax wages equal pay less pre-tax
   contributions. Maryland isn't drawn: an employer there who pays the
   employee's FAMLI contribution adds it to box 1, and it falls with payroll tax
   wages. The YAML file has that case.
2. Payroll tax wages: the twin with premiums has the other twin's wages less the
   premiums, floored at zero.
3. Reference: Social Security, Medicare and Additional Medicare tax, federal
   unemployment wages, and the contributions in the states whose base follows
   federal payroll tax wages equal the statutory rate times those wages, up to
   each cap. The rates and caps are test data, not model parameters.
4. Hawaii, which lists its own exclusions, leaves the premiums out too.

The draws cover wages at and around each cap and threshold, premiums above
wages, and pre-tax contributions, which leave both kinds of wages.
"""

import numpy as np
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation
from policyengine_us.system import system

YEAR = 2026
# Outputs are float32, whose spacing exceeds a cent above $131,072. The absolute
# part is small enough to see a cap or threshold that is off by a dollar: 0.4%
# of a dollar is the smallest such change.
RTOL = 1e-6
TOLERANCE = 0.001

# Contribution and benefit base, https://www.ssa.gov/oact/cola/cbb.html.
WAGE_BASE = 184_500
SOCIAL_SECURITY_RATE = 0.062  # 26 U.S.C. 3101(a) and 3111(a)
MEDICARE_RATE = 0.0145  # 26 U.S.C. 3101(b)(1) and 3111(b)
ADDITIONAL_MEDICARE_RATE = 0.009  # 26 U.S.C. 3101(b)(2)
ADDITIONAL_MEDICARE_THRESHOLD = 200_000  # 26 U.S.C. 3101(b)(2)(C)
FEDERAL_UNEMPLOYMENT_WAGE_BASE = 7_000  # 26 U.S.C. 3306(b)(1)
CALIFORNIA_RATE = 0.013  # EDD DE 3395, no wage limit from 2024
CONNECTICUT_RATE = 0.005  # Conn. Gen. Stat. 31-49g(b)(1)
DELAWARE_RATE = 0.008 / 2  # 19 Del. C. 3705(b): the employee's half

STATES = ("CA", "CT", "DE", "HI", "TX")
BOX_1 = ("employment_income", "irs_employment_income", "adjusted_gross_income")

wages = st.one_of(
    st.sampled_from([0, 7_000, 184_499, 184_500, 184_501, 200_000, 200_001]),
    st.integers(0, 400_000),
)
premiums = st.one_of(st.sampled_from([0, 1]), st.integers(0, 60_000))
pre_tax = st.one_of(st.just(0), st.integers(1, 12_000))
workers = st.fixed_dictionaries(
    {
        "state": st.sampled_from(STATES),
        "wages": wages,
        "premiums": premiums,
        "pre_tax": pre_tax,
    }
)


def _simulate(drawn):
    """All workers without the premiums, then all workers with them."""
    people, units, households = {}, {}, {}
    for has_premiums in (False, True):
        for i, worker in enumerate(drawn):
            name = f"{'with' if has_premiums else 'without'}_{i}"
            people[name] = {
                "age": {YEAR: 45},
                "employment_income": {YEAR: worker["wages"]},
                "pre_tax_health_insurance_premiums": {YEAR: worker["pre_tax"]},
                "s_corp_shareholder_health_insurance_premiums": {
                    YEAR: worker["premiums"] if has_premiums else 0
                },
            }
            units[name] = {"members": [name]}
            households[name] = {
                "members": [name],
                "state_code": {YEAR: worker["state"]},
            }
    return Simulation(
        tax_benefit_system=system,
        situation={"people": people, "tax_units": units, "households": households},
    )


def _close(actual, expected, name):
    np.testing.assert_allclose(
        actual, expected, rtol=RTOL, atol=TOLERANCE, err_msg=name
    )


def _check(drawn):
    simulation = _simulate(drawn)
    n = len(drawn)

    def twins(variable):
        values = simulation.calculate(variable, YEAR)
        return values[:n], values[n:]

    # 1. Box 1.
    for variable in BOX_1:
        without, with_premiums = twins(variable)
        np.testing.assert_array_equal(with_premiums, without, err_msg=variable)

    # 2. Payroll tax wages.
    shareholder_premiums = np.array([float(w["premiums"]) for w in drawn])
    without, with_premiums = twins("payroll_tax_gross_wages")
    _close(
        with_premiums,
        np.maximum(without - shareholder_premiums, 0),
        "payroll_tax_gross_wages",
    )

    # 3. Reference.
    gross = np.array([float(w["wages"]) for w in drawn] * 2)
    pre_tax_contributions = np.array([float(w["pre_tax"]) for w in drawn] * 2)
    excluded = pre_tax_contributions.copy()
    excluded[n:] += shareholder_premiums
    base = np.maximum(gross - excluded, 0)
    capped = np.minimum(base, WAGE_BASE)
    additional = ADDITIONAL_MEDICARE_RATE * np.maximum(
        base - ADDITIONAL_MEDICARE_THRESHOLD, 0
    )
    state = np.array([w["state"] for w in drawn] * 2)
    expected = {
        "irs_employment_income": np.maximum(gross - pre_tax_contributions, 0),
        "payroll_tax_gross_wages": base,
        "employee_social_security_tax": SOCIAL_SECURITY_RATE * capped,
        "employer_social_security_tax": SOCIAL_SECURITY_RATE * capped,
        "employee_medicare_tax": MEDICARE_RATE * base,
        "employer_medicare_tax": MEDICARE_RATE * base,
        "additional_medicare_tax_withheld": additional,
        "additional_medicare_tax": additional,
        "taxable_earnings_for_federal_unemployment_tax": np.minimum(
            base, FEDERAL_UNEMPLOYMENT_WAGE_BASE
        ),
        "ca_employee_state_disability_insurance_contribution": (state == "CA")
        * CALIFORNIA_RATE
        * base,
        "ct_employee_paid_leave_contribution": (state == "CT")
        * CONNECTICUT_RATE
        * capped,
        "de_employee_paid_leave_contribution": (state == "DE") * DELAWARE_RATE * capped,
        # 4. Hawaii's own list, HRS 383-11(1)(C).
        "hi_temporary_disability_insurance_wages": (state == "HI") * base,
    }
    for variable, amount in expected.items():
        _close(simulation.calculate(variable, YEAR), amount, variable)


@settings(
    max_examples=8,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(st.lists(workers, min_size=5, max_size=25))
def test_premiums_leave_payroll_tax_wages_and_stay_in_box_1(drawn):
    _check(drawn)


def test_premiums_at_each_cap_and_threshold_in_every_state():
    """Fixed workers: each of the five tested states with premiums that cross the
    wage base and the Additional Medicare Tax threshold, stop a dollar above each,
    equal wages, and exceed them."""
    _check(
        [
            {"state": state, "wages": wage, "premiums": premium, "pre_tax": pre_tax}
            for state in STATES
            for wage, premium, pre_tax in (
                (22_000, 12_000, 0),
                (190_000, 10_000, 0),
                (210_000, 15_000, 3_000),
                (184_502, 1, 0),
                (200_002, 1, 0),
                (10_000, 10_000, 0),
                (5_000, 8_000, 1_000),
                (0, 6_000, 0),
            )
        ]
    )
