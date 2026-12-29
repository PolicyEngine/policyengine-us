from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_tier_limits import (
    msp_tier_limits,
)


class msp_part_b_premium_coverage_before_medicaid(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "MSP Part B premium coverage before Medicaid eligibility"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E",
        "https://www.ecfr.gov/current/title-42/section-435.831#p-435.831(d)",
    )
    documentation = """
    Count state QMB and SLMB payments and federal MSP coverage when
    determining the premium expense for Medicaid. A state QI expansion
    depends on the outcome of that determination. A person who declines the
    program still owes the premium, so it counts as their expense.
    """

    def formula(person, period, parameters):
        enrolled = person("medicare_enrolled", period)
        monthly_standard_premium = (
            person("base_part_b_premium", period) / MONTHS_IN_YEAR
        )
        immigration_eligible = person(
            "is_federal_medicaid_immigration_status_eligible", period
        )
        monthly_coverage = 0
        for month in period.get_subperiods(MONTH):
            qmb, slmb, federal_qi = msp_tier_limits(
                person, month, parameters, before_medicaid=True
            )
            income_eligible = qmb | slmb | federal_qi
            asset_eligible = person("msp_asset_eligible", month)
            participates = person("msp_participation", month)
            eligible_for_coverage = (
                enrolled
                & income_eligible
                & asset_eligible
                & immigration_eligible
                & participates
            )
            monthly_coverage += where(
                eligible_for_coverage, monthly_standard_premium, 0
            )
        return monthly_coverage
