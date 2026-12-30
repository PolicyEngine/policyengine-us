from policyengine_us.model_api import *


class emergency_medicaid_allowed_amount(Variable):
    value_type = float
    entity = Person
    label = "Medicaid cost of qualifying emergency services before take-up"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
    )
    documentation = "Report the allowed cost of services necessary to treat the emergency condition in the month furnished. Exclude other claims and amounts already included in full-scope Medicaid. An eligibility decision alone supplies no claim value."

    # A reported claim does not repeat in subsequent months.
    def formula(person, period, parameters):
        return 0
