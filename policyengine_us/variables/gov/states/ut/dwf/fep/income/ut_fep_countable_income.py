from policyengine_us.model_api import *


class ut_fep_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah Family Employment Program countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac09_03.pdf#page=270",
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["ut_fep_countable_earned_income", "tanf_gross_unearned_income"],
        )

    def formula_2009_03_01(spm_unit, period, parameters):
        income = add(
            spm_unit,
            period,
            ["ut_fep_countable_earned_income", "tanf_gross_unearned_income"],
        )
        return income - add(spm_unit, period, ["ut_fep_child_support_paid"])
