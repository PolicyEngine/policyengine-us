from policyengine_us.model_api import *


class ca_elects_medicaid_waiver_payments_in_earned_income(Variable):
    value_type = bool
    entity = Person
    label = (
        "Elects to include excluded Medicaid waiver or IHSS payments in "
        "California earned income"
    )
    documentation = (
        "Whether the person counts all of their qualified Medicaid waiver or "
        "IHSS payments, excluded from federal gross income, as earned income "
        "for the CalEITC, YCTC and FYTC. California lets filers choose "
        "independently of the federal choice; this follows the federal "
        "EITC election unless set directly, so it also defaults to false."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.ftb.ca.gov/forms/2025/2025-3514-booklet.html",  # Line 14
        "https://www.ftb.ca.gov/file/personal/income-types/in-home-support-services.html",
    )

    def formula(person, period, parameters):
        return person("elects_medicaid_waiver_payments_in_earned_income", period)
