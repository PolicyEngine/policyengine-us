from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._qi_band import (
    reaches_qi_band,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.eligibility.has_aged_or_disabled_medicaid_besides_msp import (
    other_medicaid_buy_in,
)


class msp_part_b_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium amount covered by MSP"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E_iv",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )
    documentation = """
    Annual standard Part B premium amount paid on the enrollee's behalf through a
    Medicare Savings Program. Other aged or disabled Medicaid excludes QI,
    but leaves QMB and SLMB intact. Retain QI-band premium coverage for
    Connecticut, Maine, Massachusetts and New York pending modeling of
    higher limits, and for Illinois pending clarification of SMIB coverage.

    The coverage amount is capped at the standard Part B premium. Any IRMAA amount
    above the standard premium remains the enrollee's responsibility.
    """

    def formula(person, period, parameters):
        return person("msp_part_b_premium_coverage_before_medicaid", period)

    def formula_2024_01_01(person, period, parameters):
        state = person.household("state_code_str", period)
        income = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
        buy_in = parameters(period).gov.hhs.medicare.part_b.buy_in
        all_groups = buy_in.covers_all_medicaid_groups[state].astype(bool)
        _, excludes_qi = other_medicaid_buy_in(person, period, all_groups)
        excludes_qi = excludes_qi & ~income.state_limit_covers_qi_band[state].astype(
            bool
        )
        enrolled = person("medicare_enrolled", period)
        monthly_standard_premium = (
            person("base_part_b_premium", period) / MONTHS_IN_YEAR
        )
        # MSP coverage is a federal Medicaid benefit, so the federal Medicaid
        # immigration test (42 U.S.C. 1396b(v), 8 U.S.C. 1611(a) and 1613(a))
        # applies. State-funded Medicaid coverage does not open it.
        immigration_eligible = person(
            "is_federal_medicaid_immigration_status_eligible", period
        )
        monthly_coverage = 0
        for month in period.get_subperiods(MONTH):
            income_eligible = person("msp_income_eligible", month)
            asset_eligible = person("msp_asset_eligible", month)
            limits = parameters(
                month
            ).gov.hhs.medicare.savings_programs.eligibility.income
            in_qi_band = reaches_qi_band(
                person("msp_countable_income", month),
                person("msp_fpg", month),
                limits.slmb.fpl_limit,
            )
            eligible_for_coverage = (
                enrolled
                & income_eligible
                & asset_eligible
                & immigration_eligible
                & ~(excludes_qi & in_qi_band)
            )
            monthly_coverage += where(
                eligible_for_coverage,
                monthly_standard_premium,
                0,
            )
        return monthly_coverage
