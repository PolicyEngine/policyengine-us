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
    """Standard premium of the months in which a savings program pays it.

    ``excludes_qi`` marks people whose other Medicaid closes the QI group.
    """
    enrolled = person("medicare_enrolled", period)
    monthly_standard_premium = person("base_part_b_premium", period) / MONTHS_IN_YEAR
    # MSP coverage is a federal Medicaid benefit, so the federal Medicaid
    # immigration test (42 U.S.C. 1396b(v), 8 U.S.C. 1611(a) and 1613(a))
    # applies. State-funded Medicaid coverage does not open it.
    # NY Social Services Law 367-a(3)(a)(2) excludes anyone otherwise
    # eligible for Medicaid. Spenddown can depend on this premium itself.
    # Test with the expense before QI, without triggering a Medicaid cycle.
    state = person.household("state_code_str", period)
    income = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
    ny_expansion = (state == "NY") & (income.state_fpl_limit.qi[state] > 0)
    if np.any(ny_expansion):
        covered = parameters(period).gov.hhs.medicaid.eligibility.categories.covered
        if "is_medically_needy_for_medicaid" in covered:
            excludes_qi = excludes_qi | (
                ny_expansion & person("meets_medicaid_medically_needy_limits", period)
            )
    monthly_coverage = 0
    for month in period.get_subperiods(MONTH):
        immigration_eligible = federal_medicaid_immigration_status_eligible(
            person, month, parameters
        )
        asset_eligible = person("msp_asset_eligible", month)
        qmb, slmb, _ = msp_tier_limits(person, month, parameters)
        in_qi_band = ~qmb & ~slmb
        qi_is_closed = excludes_qi & ~person(
            "pa_spouse_without_medicaid_as_couple", month
        )
        eligible_for_coverage = (
            enrolled
            & person("msp_income_eligible", month)
            & asset_eligible
            & immigration_eligible
            & ~(qi_is_closed & in_qi_band)
        )
        monthly_coverage = monthly_coverage + where(
            eligible_for_coverage, monthly_standard_premium, 0
        )
    return monthly_coverage


class msp_part_b_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium amount covered by MSP"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E_iv",
        "https://www.nysenate.gov/legislation/laws/SOS/367-A",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )
    documentation = """
    Annual standard Part B premium amount paid on the enrollee's behalf through a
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
        state = person.household("state_code_str", period)
        income = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
        buy_in = parameters(period).gov.hhs.medicare.part_b.buy_in
        all_groups = buy_in.covers_all_medicaid_groups[state].astype(bool)
        _, excludes_qi = other_medicaid_buy_in(person, period, all_groups)
        excludes_qi = excludes_qi & ~income.state_limit_covers_qi_band[state].astype(
            bool
        )
        return covered_premium(person, period, parameters, excludes_qi)
