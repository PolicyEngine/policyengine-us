from policyengine_us.model_api import *


class part_d_lis_application_month(Variable):
    value_type = int
    entity = Person
    label = "First application month for Extra Help"
    definition_period = YEAR
    default_value = 1
    documentation = (
        "Month of first application in the benefit year, from 1 to 12. January "
        "also represents a full-year determination."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3320"
