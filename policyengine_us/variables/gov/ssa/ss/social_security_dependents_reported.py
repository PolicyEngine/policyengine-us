from policyengine_us.model_api import *


class social_security_dependents_reported(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security dependents benefits"
    unit = USD
    documentation = (
        "Reported annual Social Security dependents benefits, before any "
        "Government Pension Offset. For 2021-2023 with a noncovered "
        "government pension, report the amount before the offset; the model "
        "applies it to the benefit."
    )
    uprating = "calibration.gov.irs.soi.social_security_per_capita"
