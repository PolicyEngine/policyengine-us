from policyengine_us.model_api import *


class ut_fep_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah FEP countable income for the payment standard test"
    unit = USD
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=212"
    defined_for = StateCode.UT

    adds = [
        "ut_fep_countable_earned_income",
        "ut_fep_gross_unearned_income_person",
    ]
    subtracts = ["ut_fep_child_support_deduction"]
