from policyengine_us.model_api import *


class pell_grant_dependent_income_tax_paid(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant dependent student income tax paid"
    documentation = (
        "Federal income tax paid on a dependent student's own return (Form "
        "1040 line 24), Formula A line 23 of the Student Aid Index formula. "
        "The model does not compute a dependent's own return tax, so this is "
        "an input. Only a tax unit dependent's value counts, applied in "
        "pell_grant_dependent_other_allowances."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087oo#g",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=13",
    )
