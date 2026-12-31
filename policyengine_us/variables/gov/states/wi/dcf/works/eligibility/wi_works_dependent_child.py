from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    dependent_children,
)
from policyengine_us.variables.gov.states.wi.dcf.works.eligibility._wi_works_family import (
    resident_parents,
)


class wi_works_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Wisconsin Works dependent child"
    definition_period = YEAR
    reference = "https://docs.legis.wisconsin.gov/document/statutes/49.141(1)(c)"
    defined_for = StateCode.WI

    def formula(person, period, parameters):
        child_age = dependent_children(person, period, parameters)
        first, second = resident_parents(person, period, child_age)
        return child_age & ((first >= 0) | (second >= 0))
