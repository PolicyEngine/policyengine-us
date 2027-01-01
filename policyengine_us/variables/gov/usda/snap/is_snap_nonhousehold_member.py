from policyengine_us.model_api import *


class is_snap_nonhousehold_member(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "SNAP nonhousehold member"
    reference = "https://www.law.cornell.edu/cfr/text/7/273.11#d"

    def formula(person, period, parameters):
        return person("is_snap_ineligible_student", period) | person(
            "is_snap_institution_resident", period
        )
