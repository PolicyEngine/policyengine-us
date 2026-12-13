from policyengine_us.model_api import *


class dc_gac_cost_of_producing_income(Variable):
    value_type = float
    entity = Person
    label = "DC GAC child's allowable cost of producing income"
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(f)"
    unit = USD
    documentation = "Monthly costs allowed by rule that have not already been deducted in calculating business income."
    defined_for = "dc_gac_eligible_child"
