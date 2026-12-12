from policyengine_us.model_api import *


class gross_medicare_part_a_premium_if_enrolled(Variable):
    value_type = float
    entity = Person
    label = "Gross Medicare Part A premium for covered months"
    unit = USD
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/cfr/text/42/406.32#f"
    defined_for = "medicare_part_a_enrolled"
    adds = ["base_part_a_premium"]
