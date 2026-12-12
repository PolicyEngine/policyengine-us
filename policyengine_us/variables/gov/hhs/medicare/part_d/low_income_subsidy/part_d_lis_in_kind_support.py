from policyengine_us.model_api import *


class part_d_lis_in_kind_support(Variable):
    value_type = float
    entity = Person
    label = "Countable in-kind support for Extra Help before 2010"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Annual food and shelter support valued under the rules for claims "
        "filed before 2010, including the cap in 20 CFR 418.3345."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3335"
