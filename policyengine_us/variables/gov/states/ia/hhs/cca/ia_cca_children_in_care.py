from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    is_covered,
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
        # A child is in care if they have childcare hours scheduled. If the
        # entries show the family, only the adults' application counts here. A
        # child in free care doesn't, and neither does a child in basic care if
        # income is over the limit for basic care.
        return spm_unit.sum(is_covered(person, period))
