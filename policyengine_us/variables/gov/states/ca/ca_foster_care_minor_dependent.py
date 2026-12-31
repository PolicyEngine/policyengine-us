from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.ca_foster_care_placement_type import (
    effective_placement,
    is_afdc_fc,
)


class ca_foster_care_minor_dependent(Variable):
    value_type = bool
    entity = Person
    label = "California foster care minor dependent"
    definition_period = MONTH
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        age = person("age_in_month", period)
        p = parameters(period).gov.states.ca.foster_care
        age_eligible = age < p.age_threshold
        placement = effective_placement(person, period, parameters, infant=False)
        arc = placement == placement.possible_values.APPROVED_RELATIVE_CAREGIVER
        return age_eligible & (is_afdc_fc(placement) | arc)
