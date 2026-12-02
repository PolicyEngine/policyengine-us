from policyengine_us.model_api import *


class wi_works_completes_secondary_school_before_19(Variable):
    value_type = bool
    entity = Person
    label = "Expected to complete secondary school before age 19 for Wisconsin Works"
    definition_period = YEAR
    reference = "https://docs.legis.wisconsin.gov/document/statutes/49.141(1)(c)"
