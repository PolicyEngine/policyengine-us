from policyengine_us.model_api import *


class nc_tanf_expected_to_graduate_by_19(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Expected to graduate from high school by the month of the 19th birthday for North Carolina Work First"
    documentation = (
        "At age 18, Work First uses this expectation together with "
        "is_in_secondary_school to determine whether the pupil counts as a child."
    )
    reference = "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=12"
