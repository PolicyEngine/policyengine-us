from policyengine_us.model_api import *


class md_medicaid_ltss_annual_seasonal_or_irregular_earned_income(Variable):
    value_type = float
    entity = Person
    label = (
        "Maryland Medicaid LTSS expected annual seasonal or irregular gross earnings"
    )
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Expected annual gross earned income for a Maryland MAGI-exempt "
        "institutional Medicaid applicant who works less than 12 months per "
        "year on an annual salary, is self-employed, or has irregular or "
        "seasonal earnings under COMAR 10.09.24.07F(4) and Maryland Medicaid "
        "Manual Section 1000 (p. 11). When supplied (>= 0) in Maryland, "
        "replaces receipt-month wages with one-half of the expected annual "
        "gross earnings projected over the 6-month budget period "
        "(0.5 * annual / 6 = annual / 12 per month). Defaults to -1 "
        "(unspecified, preserving regular monthly earnings)."
    )
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.07",
        "https://health.maryland.gov/mmcp/Medicaid%20Manual/Section%201000-Eligibility%20for%20Institutionalized%20Persons.Final%205-15-14.pdf#page=11",
    )
