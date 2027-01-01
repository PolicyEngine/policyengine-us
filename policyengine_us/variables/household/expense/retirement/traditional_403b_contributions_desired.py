from policyengine_us.model_api import *


class traditional_403b_contributions_desired(Variable):
    value_type = float
    entity = Person
    label = "Desired traditional 403(b) contributions"
    unit = USD
    documentation = (
        "Requested amount before federal limits. Use k403b_standard_catch_up_only "
        "if the plan omits the higher age catch-up. Limit requests yourself "
        "for other plan terms. A positive actual payment replaces this request."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
