from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.dc_ccsp_eligible import (
    payment_children,
)


class dc_ccsp_is_second_youngest_child(Variable):
    value_type = bool
    entity = Person
    label = (
        "Person is the second youngest child for DC Child Care Subsidy Program (CCSP) "
    )
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/Sliding%20Fee%20Scale.pdf"
    definition_period = MONTH

    def formula(person, period, parameters):
        # the copay applies to the two youngest children
        eligible = payment_children(person, period)
        age = person("age_in_month", period)
        spm_unit = person.spm_unit
        return person.get_rank(spm_unit, age, eligible) == 1
