from policyengine_us.model_api import *


class ky_medicaid_ltss_receives_magi_medicaid_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky Medicaid LTSS receives MAGI Medicaid explicitly supplied"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set automatically when "
        "ky_medicaid_ltss_receives_magi_medicaid is explicitly supplied for a "
        "person-month so an explicit monthly value overrides the explicit "
        "annual medicaid_category fallback while omitted rows still honor "
        "explicit annual MAGI medicaid_category values."
    )

    def formula(person, period, parameters):
        return False
