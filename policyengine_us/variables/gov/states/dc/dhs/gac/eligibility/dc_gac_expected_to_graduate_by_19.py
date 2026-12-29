from policyengine_us.model_api import *


class dc_gac_expected_to_graduate_by_19(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Expected to complete secondary school or equivalent training by age 19"
    documentation = (
        "Enter true if the student was expected to graduate by their 19th "
        "birthday under the historical DC public assistance definition of a minor."
    )
    reference = "https://code.dccouncil.gov/us/dc/council/laws/docs/12-241.pdf#page=4"
