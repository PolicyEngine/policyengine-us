from policyengine_us.model_api import *


class msp_part_b_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium amount covered by MSP"
    definition_period = MONTH
    reference = (
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.ecfr.gov/current/title-42/section-407.40#p-407.40(c)(1)",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )
    documentation = """
    Monthly standard Part B premium amount paid on the enrollee's behalf through a
    Medicare Savings Program-like pathway.

    This uses the MSP income and asset rules and
    is_federal_medicaid_immigration_status_eligible directly and intentionally avoids
    the modeled Medicaid exclusion used in QI eligibility because that path reaches the
    medically needy Medicaid formula, which depends on medical_out_of_pocket_expenses
    and would create a cycle in SPM MOOP calculations.

    The coverage amount is capped at the standard Part B premium. Any IRMAA amount
    above the standard premium remains the enrollee's responsibility.
    """

    def formula(person, period, parameters):
        # A buy-in state enrolls a member of its buy-in group in Part B
        # (42 CFR 407.40(c)(1)), so the gate is Medicare enrollment rather
        # than reported Part B enrollment.
        enrolled = person("medicare_enrolled", period.this_year)
        # MSP coverage is a federal Medicaid benefit, so the federal Medicaid
        # immigration test (42 U.S.C. 1396b(v), 8 U.S.C. 1611(a) and 1613(a))
        # applies. State-funded Medicaid coverage does not open it.
        immigration_eligible = person(
            "is_federal_medicaid_immigration_status_eligible", period.this_year
        )
        income_eligible = person("msp_income_eligible", period)
        asset_eligible = person("msp_asset_eligible", period)
        covered = enrolled & immigration_eligible & income_eligible & asset_eligible
        return where(covered, person("base_part_b_premium", period), 0)
