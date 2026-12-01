from policyengine_us.model_api import *


class vt_ccfap_has_protective_services_authorization(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Has Vermont CCFAP Protective Services Authorization"
    documentation = "Whether this child has an active Vermont Protective Services Authorization for child care in the month."
    reference = "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1105-Asset-Limit.pdf#page=2"

    def formula(person, period):
        # An authorization input applies only to its own month.
        return False
