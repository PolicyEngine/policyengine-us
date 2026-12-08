from policyengine_us.model_api import *


class ca_eitc_excluded_medicaid_waiver_payments(Variable):
    value_type = float
    entity = Person
    label = (
        "Excluded Medicaid waiver or IHSS payments left out of California earned income"
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.ftb.ca.gov/forms/2025/2025-3514-booklet.html",  # Lines 13-14
        "https://www.ftb.ca.gov/file/personal/income-types/in-home-support-services.html",
    )

    def formula(person, period, parameters):
        # FTB 3514 line 13 includes all Medicaid waiver and IHSS payments,
        # even if nontaxable for federal purposes; line 14 subtracts the
        # nontaxable ones unless the person elects to include them, all or
        # none.
        excluded = person("excluded_medicaid_waiver_payments", period)
        elects = person("ca_elects_medicaid_waiver_payments_in_earned_income", period)
        return excluded * ~elects
