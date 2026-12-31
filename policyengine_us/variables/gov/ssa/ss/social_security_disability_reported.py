from policyengine_us.model_api import *


class social_security_disability_reported(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security disability benefits (SSDI)"
    unit = USD
    uprating = "calibration.gov.irs.soi.social_security_per_capita"
