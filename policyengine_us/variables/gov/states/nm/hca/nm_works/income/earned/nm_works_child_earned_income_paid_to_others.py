from policyengine_us.model_api import *


class nm_works_child_earned_income_paid_to_others(Variable):
    value_type = float
    entity = Person
    label = "New Mexico Works child's earned income paid to someone else"
    unit = USD
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0520.html"
    documentation = (
        "Enter on the child's record the portion of their reported earnings "
        "paid to someone else and available to the benefit group. Defaults to "
        "zero, treating reported earnings as paid directly to the child."
    )
