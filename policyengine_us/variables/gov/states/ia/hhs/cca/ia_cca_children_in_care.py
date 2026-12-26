from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    is_in_adults_care,
)


class ia_cca_children_in_care(Variable):
    value_type = int
    entity = SPMUnit
    label = "Iowa CCA number of children in care"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=15"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # A child is in care if they have childcare hours scheduled.
        return spm_unit.sum(is_in_adults_care(person, period))
