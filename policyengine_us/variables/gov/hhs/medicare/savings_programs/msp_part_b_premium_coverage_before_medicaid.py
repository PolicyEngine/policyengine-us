from policyengine_us.model_api import *


class msp_part_b_premium_coverage_before_medicaid(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium amount covered by MSP before Medicaid eligibility"
    definition_period = YEAR
    reference = (
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )
    documentation = """
    Provisional standard Part B coverage for the Medicaid expense test.
    Apply MSP income, asset and immigration rules before checking other
    Medicaid eligibility so spenddown cannot depend on its own result.
    """

    def formula(person, period, parameters):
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
            eligible_for_coverage = (
                enrolled & income_eligible & asset_eligible & immigration_eligible
            )
            monthly_coverage += where(
                eligible_for_coverage,
                monthly_standard_premium,
                0,
            )
        return monthly_coverage
