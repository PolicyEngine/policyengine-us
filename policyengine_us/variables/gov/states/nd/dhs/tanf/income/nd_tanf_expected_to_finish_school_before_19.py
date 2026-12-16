from policyengine_us.model_api import *


class nd_tanf_expected_to_finish_school_before_19(Variable):
    value_type = bool
    entity = Person
    label = "Expected to finish school before age 19 for North Dakota TANF"
    documentation = "Whether the student is reasonably expected to complete elementary, high school, or equivalent training before their 19th birthday, as assessed in the benefit month."
    definition_period = MONTH
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=34"
    defined_for = StateCode.ND
