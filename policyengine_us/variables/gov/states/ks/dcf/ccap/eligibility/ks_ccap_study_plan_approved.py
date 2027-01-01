from policyengine_us.model_api import *


class ks_ccap_study_plan_approved(Variable):
    value_type = bool
    entity = Person
    label = "Kansas DCF approved study plan for CCAP"
    definition_period = MONTH
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2810.htm#2820",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2835.htm",
    )
    documentation = (
        "Report each month DCF approves education or training under the "
        "reduced work requirement. Enrollment alone is insufficient."
    )

    def formula(person, period, parameters):
        return False
