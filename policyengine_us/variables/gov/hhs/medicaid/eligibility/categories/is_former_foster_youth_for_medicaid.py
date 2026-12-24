from policyengine_us.model_api import *


class is_former_foster_youth_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the federal former foster care Medicaid group"
    documentation = (
        "Uses the modeled California Former Foster Youth Program pathway "
        "for foster care history and applies the federal Medicaid immigration test."
    )
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.150"
    defined_for = "ca_ffyp_eligible"

    def formula(person, period, parameters):
        return person("is_federal_medicaid_immigration_status_eligible", period)
