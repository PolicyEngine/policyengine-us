from policyengine_us.model_api import *


class mi_ccap_weekly_school_hours(Variable):
    value_type = float
    entity = Person
    unit = "hour"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MI
    label = "Weekly school or training hours for Michigan CDC"
    documentation = (
        "Enter weekly hours of class, required lab and approved study or tutoring "
        "for high school completion, job training or college. Count up to one "
        "hour of study or tutoring for each hour of class or required lab. "
        "Exclude graduate, medical and law school hours. Leaving this blank "
        "or entering zero changes nothing."
    )
    reference = (
        # PDF pages 9-12
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EXF/BP/Public/BEM/703.pdf#page=9",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EXF/BP/Public/BEM/710.pdf#page=1",
    )
