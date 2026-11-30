from policyengine_us.model_api import *


class ut_fep_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah Family Employment Program countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 211-212
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211",
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=126",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["ut_fep_countable_earned_income", "tanf_gross_unearned_income"],
        )

    def formula_2019_06_01(spm_unit, period, parameters):
        income = add(
            spm_unit,
            period,
            ["ut_fep_countable_earned_income", "tanf_gross_unearned_income"],
        )
        # The support expense represents legally owed payments outside the unit.
        return income - add(spm_unit, period, ["child_support_expense"])
