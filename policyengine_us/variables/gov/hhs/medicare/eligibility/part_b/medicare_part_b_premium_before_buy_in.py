from policyengine_us.model_api import *


class medicare_part_b_premium_before_buy_in(Variable):
    value_type = float
    entity = Person
    label = "Medicare Part B premium before the Medicaid buy-in"
    unit = USD
    definition_period = YEAR
    defined_for = "medicare_part_b_enrolled"
    reference = (
        "https://www.ecfr.gov/current/title-42/section-407.42",
        "https://www.ecfr.gov/current/title-42/section-435.831#p-435.831(d)",
        "https://uscode.house.gov/us/usc/t42/s1395v/#d",
    )
    documentation = (
        "Annual Part B expense for Medicaid spend-down under 42 CFR 435.831(d). "
        "Provisional coverage deducts QMB, SLMB and federal QI payments. "
        "The expense remains independent of the final bill, which accounts "
        "for expanded QI and state buy-in after Medicaid eligibility is known."
    )

    def formula(person, period, parameters):
        gross_premium = person("gross_medicare_part_b_premium", period)
        msp_coverage = person("msp_part_b_premium_coverage_before_medicaid", period)
        return max_(gross_premium - msp_coverage, 0)
