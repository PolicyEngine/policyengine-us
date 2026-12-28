from policyengine_us.model_api import *


class part_d_lis_social_security_cola_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Social Security COLA excluded by Extra Help"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Amount of the Social Security COLA received in the determination period "
        "through the month following publication of the new annual poverty guidelines."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3340"
