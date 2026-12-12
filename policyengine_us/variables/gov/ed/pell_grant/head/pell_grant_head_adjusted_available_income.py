from policyengine_us.model_api import *


class pell_grant_head_adjusted_available_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head adjusted available income"
    documentation = (
        "Available income plus the contribution from assets of a dependent "
        "student's parents, or of an independent student and spouse (Formula "
        "A line 18 of the Student Aid Index formula). May be negative."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087oo#b_1",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=12",
    )
    adds = [
        "pell_grant_head_available_income",
        "pell_grant_contribution_from_assets",
    ]
