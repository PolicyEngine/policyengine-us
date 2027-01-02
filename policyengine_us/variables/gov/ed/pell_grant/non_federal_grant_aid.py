from policyengine_us.model_api import *


class non_federal_grant_aid(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    default_value = 0
    label = "Non-federal grant aid for Pell Grant eligibility"
    documentation = (
        "Grants and scholarships for the award year from states, colleges, "
        "employers, and private sources. Exclude Pell Grants, other federal "
        "aid, and amounts excluded under section 480(i) of the Higher Education Act."
    )
    reference = (
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title20-section1070a#d_6",
        "https://www.ecfr.gov/current/title-34/section-690.5",
    )
