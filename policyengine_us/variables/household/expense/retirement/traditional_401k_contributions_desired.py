from policyengine_us.model_api import *


class traditional_401k_contributions_desired(Variable):
    value_type = float
    entity = Person
    label = "Desired traditional 401(k) contributions"
    unit = USD
    documentation = (
        "Traditional 401(k) contributions before statutory contribution limits."
        " Enter no more than the plan accepts. It may offer no catch-up or "
        "omit the higher catch-up for ages 60 through 63."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income"
