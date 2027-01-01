from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    federal_medicaid_immigration_status_eligible,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.msp_participation import (
    ssi_brings_medicaid,
)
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
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )
    documentation = """
    Provisional standard Part B coverage for the Medicaid expense test.
    Count state QMB and SLMB payments and federal MSP coverage before
    checking other Medicaid eligibility, so spenddown cannot depend on its
    own result. A state QI expansion depends on the outcome of that
    determination. A person who declines the program still owes the premium,
    so it counts as their expense.
    """

    def formula(person, period, parameters):
        enrolled = person("medicare_enrolled", period)
        monthly_standard_premium = (
            person("base_part_b_premium", period) / MONTHS_IN_YEAR
        )
        # MSP coverage is a federal Medicaid benefit, so the federal Medicaid
        # immigration test (42 U.S.C. 1396b(v), 8 U.S.C. 1611(a) and 1613(a))
        # applies. State-funded Medicaid coverage does not open it.
        takes_up = person("takes_up_msp_if_eligible", period)
        automatic = ssi_brings_medicaid(
            person, period, parameters, before_medicaid=True
        )
        monthly_coverage = 0
        for month in period.get_subperiods(MONTH):
            immigration_eligible = federal_medicaid_immigration_status_eligible(
                person, month, parameters
            )
            qmb, slmb, federal_qi = msp_tier_limits(
                person, month, parameters, before_medicaid=True
            )
            income_eligible = qmb | slmb | federal_qi
            asset_eligible = person("msp_asset_eligible", month)
            receives_ssi = (person("ssi", month) > 0) | person("receives_ssi", month)
            participates = takes_up | (receives_ssi & automatic)
            eligible_for_coverage = (
                enrolled
                & income_eligible
                & asset_eligible
                & immigration_eligible
                & participates
            )
            monthly_coverage = monthly_coverage + where(
                eligible_for_coverage, monthly_standard_premium, 0
            )
        return monthly_coverage
