from policyengine_us.model_api import *


class test_railroad_annuity_part(Variable):
    label = "Railroad annuity component for projection tests"
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    uprating = "gov.ssa.uprating"


class railroad_benefits(Variable):
    label = "Railroad benefits for split-income projection tests"
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    adds = ["test_railroad_annuity_part"]


class split_railroad_income(Reform):
    def apply(self):
        self.add_variable(test_railroad_annuity_part)
        self.replace_variable(railroad_benefits)
