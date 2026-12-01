from policyengine_us.model_api import *


class part_d_lis_countable_life_insurance_value(Variable):
    value_type = float
    entity = Person
    label = "Countable life insurance cash value before 2010"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Annual cash surrender value of life insurance after the applicable "
        "exclusions in 20 CFR 416.1230. It is included only for years before 2010."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3425"
