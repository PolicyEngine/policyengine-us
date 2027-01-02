from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class ca_infant_supplement_plan_rate(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CA
    label = "California infant supplement increase per covered child"
    reference = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11465."

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.cdss.infant_supplement
        placement = person("ca_foster_care_placement_type", period)
        types = placement.possible_values
        whole_family = (placement == types.WHOLE_FAMILY_FOSTER_HOME) | (
            placement == types.KIN_GAP_WHOLE_FAMILY_FOSTER_HOME
        )
        silp = (
            (placement == types.SUPERVISED_INDEPENDENT_LIVING)
            & p.silp_plan_eligible
            & (each_age_in_month(person, period) >= p.silp_min_age)
        )
        return (whole_family | silp) * p.plan_increase
