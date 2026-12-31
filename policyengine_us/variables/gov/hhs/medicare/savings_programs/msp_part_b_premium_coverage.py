from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import temporary_override_branch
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

    medicaid_eligible = None
    # Where the state's agreement pays Part B for every Medicaid group, a person
    # with other Medicaid owes no premium either.
    all_groups = (
        parameters(period)
        .gov.hhs.medicare.part_b.buy_in.covers_all_medicaid_groups[
            person.household("state_code_str", period)
        ]
        .astype(bool)
    )
    monthly_coverage = 0
    for month in period.get_subperiods(MONTH):
        immigration_eligible = federal_medicaid_immigration_status_eligible(
            person, month, parameters
        )
        asset_eligible = person("msp_asset_eligible", month)
        qmb, slmb, qi = msp_tier_limits(person, month, parameters)
        _, _, federal_qi = msp_tier_limits(
            person, month, parameters, before_medicaid=True
        )
        in_qi_band = ~qmb & ~slmb
        qi_is_closed = excludes_qi & ~person(
            "pa_spouse_without_medicaid_as_couple", month
        )
        expanded_qi = in_qi_band & qi & ~federal_qi & ~all_groups
        eligible_for_coverage = (
            enrolled
            & person("msp_income_eligible", month)
            & asset_eligible
            & immigration_eligible
            & ~(qi_is_closed & in_qi_band)
        )
        # 42 U.S.C. 1396a(a)(10)(E)(iv) gives other Medicaid priority over QI.
        if expanded_qi.any():
            if medicaid_eligible is None:
                # Medicaid also checks tax filing status, which can reach the
                # final bill via itemized deductions. Use the spend-down
                # premium for that calculation only, once per year.
                provisional = person("medicare_part_b_premium_before_buy_in", period)
                with temporary_override_branch(
                    person.simulation,
                    "medicaid_before_expanded_qi",
                    period,
                    {"medicare_part_b_premium": provisional},
                ) as branch:
                    applicant = branch.populations["person"]
                    medicaid_eligible = applicant("is_medicaid_eligible", period)
            eligible_for_coverage = eligible_for_coverage & ~(
                expanded_qi & medicaid_eligible
            )
        monthly_coverage += where(eligible_for_coverage, monthly_standard_premium, 0)
    return monthly_coverage


class msp_part_b_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium amount covered by MSP"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E_iv",
        "https://www.ecfr.gov/current/title-42/section-435.125",
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=60",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )
    documentation = """
    Annual standard Part B premium amount paid on the enrollee's behalf through a
    Medicare Savings Program. Other Medicaid eligibility blocks a state's
    expanded QI payment after spend-down, except where the state's agreement
    pays Part B for every Medicaid group. QMB and SLMB remain payable.
    The final bill credits the larger of MSP coverage and Medicaid buy-in.
    Within the federal QI band the existing aged or disabled Medicaid test applies.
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
