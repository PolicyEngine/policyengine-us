from policyengine_us.model_api import *


class dc_ccsp_child_in_approved_period(Variable):
    value_type = bool
    entity = Person
    label = "Child is in their own approved DC Child Care Subsidy Program period"
    definition_period = MONTH
    defined_for = StateCode.DC
    documentation = (
        "Whether this month is within the child's existing approved eligibility "
        "period. Use false for a child being assessed at initial determination "
        "or redetermination."
    )
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=30"

    def formula(person, period, parameters):
        return person.filled_array(False)
