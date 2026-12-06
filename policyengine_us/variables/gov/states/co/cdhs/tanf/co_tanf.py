from policyengine_us.model_api import *


class co_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado TANF"
    unit = USD
    definition_period = YEAR
    defined_for = "co_tanf_eligible"

    def formula(spm_unit, period, parameters):
        grant_standard = spm_unit("co_tanf_grant_standard", period)
        earned = spm_unit("co_tanf_countable_earned_income_grant_standard", period)
        unearned = spm_unit("co_tanf_countable_gross_unearned_income", period)
        # A supplied total is also the unearned-income amount for payment.
        if not has_input_for_period(
            spm_unit.simulation, "co_tanf_countable_gross_unearned_income", period
        ):
            exempt_months = sum(
                parameters(
                    month
                ).gov.states.co.cdhs.tanf.income.child_support.exclude_from_grant
                for month in period.get_subperiods(MONTH)
            )
            child_support = spm_unit("co_tanf_countable_child_support", period)
            unearned = unearned - child_support * (exempt_months / MONTHS_IN_YEAR)
        grant_income = earned + unearned
        benefit = max_(grant_standard - grant_income, 0)
        return min_(benefit, grant_standard)
