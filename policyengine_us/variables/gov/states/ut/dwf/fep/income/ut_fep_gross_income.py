from policyengine_us.model_api import *


class ut_fep_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah Family Employment Program gross income"
    unit = USD
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211"
    defined_for = StateCode.UT

    adds = [
        "ut_fep_gross_earned_income_person",
        "ut_fep_gross_unearned_income_person",
    ]
