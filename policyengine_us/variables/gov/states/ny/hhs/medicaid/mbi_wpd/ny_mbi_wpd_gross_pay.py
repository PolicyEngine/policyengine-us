from policyengine_us.model_api import *


class ny_mbi_wpd_gross_pay(Variable):
    value_type = float
    entity = Person
    label = "New York MBI-WPD gross pay including gross self-employment receipts for the work test"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/04adm-5.pdf#page=9",
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/10adm-2.pdf#page=4",
    )

    def formula(person, period, parameters):
        # Report gross receipts directly when they differ from net business
        # earnings. Restore excluded payroll premiums only up to wages.
        wages = max_(person("employment_income", period), 0)
        pretax = max_(person("pre_tax_health_insurance_premiums", period), 0)
        pay = person("ny_mbi_wpd_earned_income", period) + min_(wages, pretax)
        return max_(pay, wages)
