from policyengine_us.model_api import *


class de_tanf_earned_income_disregard_suspended(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Delaware TANF suspended for an extra paycheck"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5"
    documentation = (
        "Whether TANF was suspended for this month because of an extra paycheck."
    )

    def formula(entity, period, parameters):
        return np.zeros(entity.count, dtype=bool)
