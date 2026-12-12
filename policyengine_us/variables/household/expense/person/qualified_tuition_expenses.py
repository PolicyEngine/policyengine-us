from policyengine_us.model_api import *


class qualified_tuition_expenses(Variable):
    value_type = float
    entity = Person
    label = "Qualified tuition expenses"
    documentation = (
        "Tuition and fees required for this person's enrollment or attendance "
        "at an eligible postsecondary institution. This is the model's only "
        "postsecondary tuition input: the American Opportunity and Lifetime "
        "Learning credits, the federal tuition and fees deduction, and the "
        "state tuition credits, deductions and subtractions all read it. "
        "K-12 tuition is a separate input, k12_tuition_and_fees."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/25A#f_1"
    uprating = "gov.bls.cpi.cpi_u_less_food_and_energy"
