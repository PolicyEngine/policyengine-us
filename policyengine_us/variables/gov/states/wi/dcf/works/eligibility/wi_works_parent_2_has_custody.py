from policyengine_us.model_api import *


class wi_works_parent_2_has_custody(Variable):
    value_type = bool
    default_value = True
    entity = Person
    definition_period = YEAR
    label = "Parent 2 qualifies as a custodial parent for Wisconsin Works"
    documentation = "On the child, set false if parent_2_id identifies a stepparent or a parent excluded by a custody determination. Otherwise presume the reported parent qualifies."
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/141/1"
