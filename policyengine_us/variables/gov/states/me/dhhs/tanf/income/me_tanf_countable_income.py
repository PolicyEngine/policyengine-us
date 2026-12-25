from policyengine_us.model_api import *


class me_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-331",
        # 10-144 C.M.R. Ch. 331, Ch. IV, Section E(4)-(5)
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=9",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        income = add(
            spm_unit,
            period,
            ["me_tanf_countable_earned_income", "me_tanf_countable_unearned_income"],
        )
        return max_(income - spm_unit("me_tanf_dependent_allocation", period), 0)
