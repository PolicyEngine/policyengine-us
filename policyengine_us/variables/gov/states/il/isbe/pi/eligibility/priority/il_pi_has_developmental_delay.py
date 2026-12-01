from policyengine_us.model_api import *


class il_pi_has_developmental_delay(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Household has developmental delay or disability for Illinois PI"
    definition_period = YEAR
    reference = "https://www.isbe.net/Documents/Prevention-Initiative-Eligibility-Form.pdf#page=2"
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        # Factor 18: Member of household has developmental delay or disability
        household = spm_unit.household
        has_disability = household.members("is_disabled", period)
        has_dev_delay = household.members("has_developmental_delay", period)
        return household.any(has_disability | has_dev_delay)
