from policyengine_us.model_api import *


class nm_works_high_school_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Enrolled in high school for New Mexico Works"
    definition_period = MONTH
    defined_for = StateCode.NM
    documentation = "True for months in which the student is enrolled in high school, including the graduation month. Standalone vocational or technical training outside high school does not qualify."
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0420.html"
