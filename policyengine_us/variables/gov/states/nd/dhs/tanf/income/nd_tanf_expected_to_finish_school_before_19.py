from policyengine_us.model_api import *


class nd_tanf_expected_to_finish_school_before_19(Variable):
    value_type = bool
    entity = Person
    label = "Expected to finish school before age 19 for North Dakota TANF"
    documentation = (
        "Whether an 18-year-old is expected to finish elementary school, high "
        "school or equivalent training before turning 19."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=34"

    def formula(person, period, parameters):
        # Without a formula, an entry would carry over to later months.
        return person.filled_array(False)
