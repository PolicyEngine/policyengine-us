from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    federal_medicaid_immigration_status_eligible,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.eligibility.has_aged_or_disabled_medicaid_besides_msp import (
    other_medicaid_buy_in,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_tier_limits import (
    msp_tier_limits,
)


def covered_premium(person, period, parameters, excludes_qi=False):
    """Standard Part B premium for one month, excluding other Medicaid from QI."""
    year = period.this_year
    qmb, slmb, _ = msp_tier_limits(person, period, parameters)
    qi_is_closed = excludes_qi & ~person("pa_spouse_without_medicaid_as_couple", period)
    covered = (
        person("medicare_enrolled", year)
        & federal_medicaid_immigration_status_eligible(person, period, parameters)
        & person("msp_income_eligible", period)
        & person("msp_asset_eligible", period)
        & ~(qi_is_closed & ~qmb & ~slmb)
    )
    return where(covered, person("base_part_b_premium", period), 0)


class msp_part_b_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium amount covered by MSP"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E_iv",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.ecfr.gov/current/title-42/section-407.40#p-407.40(c)(1)",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )
    documentation = """
    Monthly standard Part B premium amount paid on the enrollee's behalf through a
    Medicare Savings Program. Other aged or disabled Medicaid excludes QI,
    but leaves QMB and SLMB intact, each at the state's own income limit.
    Retain QI-band premium coverage for Illinois pending clarification of
    SMIB coverage.

    The coverage amount is capped at the standard Part B premium. Any IRMAA amount
    above the standard premium remains the enrollee's responsibility.
    """

    def formula(person, period, parameters):
        return covered_premium(person, period, parameters)

    def formula_2024_01_01(person, period, parameters):
        state = person.household("state_code_str", period.this_year)
        income = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
        buy_in = parameters(period).gov.hhs.medicare.part_b.buy_in
        all_groups = buy_in.covers_all_medicaid_groups[state].astype(bool)
        _, excludes_qi = other_medicaid_buy_in(person, period.this_year, all_groups)
        excludes_qi = excludes_qi & ~income.state_limit_covers_qi_band[state].astype(
            bool
        )
        return covered_premium(person, period, parameters, excludes_qi)
