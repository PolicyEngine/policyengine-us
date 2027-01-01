from policyengine_us.model_api import *


class sd_cca_protective_services_asset_waiver_approved(Variable):
    """Whether South Dakota approved the asset waiver for this child's care this month."""

    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.SD
    label = "South Dakota CCA protective services asset waiver approved"
    reference = "https://dss.sd.gov/docs/childcare/state_plan/2025-2027/2025-2027_State_Plan_original.pdf#page=27"

    def formula(person, period, parameters):
        # An approval applies only to the months it covers.
        return False
