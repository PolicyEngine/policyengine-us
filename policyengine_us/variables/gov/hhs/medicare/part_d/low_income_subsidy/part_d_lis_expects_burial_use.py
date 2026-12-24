from policyengine_us.model_api import *


class part_d_lis_expects_burial_use(Variable):
    value_type = bool
    entity = Person
    label = "Expects to use resources for burial or funeral expenses"
    definition_period = YEAR
    default_value = True
    documentation = (
        "Set false when the applicant declares that they expect to use none of "
        "their resources for burial or funeral expenses. Provide separately for "
        "each spouse living with the applicant."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3425"
