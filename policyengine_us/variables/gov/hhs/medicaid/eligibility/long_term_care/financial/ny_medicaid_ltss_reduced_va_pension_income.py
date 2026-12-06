from policyengine_us.model_api import *


class ny_medicaid_ltss_reduced_va_pension_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = 0
    label = "New York Medicaid LTSS reduced VA pension allowance"
    documentation = (
        "Monthly reduced veteran's pension under 38 U.S.C. § 5503(f) (or "
        "38 CFR § 3.701 election), allotted as a personal needs allowance up "
        "to $90/month under 18 NYCRR § 360-4.9(a)(1) and (a)(5)(viii)."
    )
    reference = ("https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.9",)

    def formula(person, period, parameters):
        return person.empty_array()
