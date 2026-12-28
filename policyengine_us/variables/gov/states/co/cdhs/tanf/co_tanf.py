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
        income = add(
            spm_unit,
            period,
            [
                "co_tanf_countable_earned_income_grant_standard",
                "co_tanf_countable_gross_unearned_income",
            ],
        )
        # A supplied total is also the unearned-income amount for payment.
        simulation = spm_unit.simulation
        holder = simulation.get_holder("co_tanf_countable_gross_unearned_income")
        if period not in holder.get_input_periods(simulation.branch_name):
            exempt_months = sum(
                parameters(
                    month
                ).gov.states.co.cdhs.tanf.income.child_support.exclude_from_grant
                for month in period.get_subperiods(MONTH)
            )
            child_support = spm_unit("co_tanf_countable_child_support", period)
            income = income - child_support * (exempt_months / MONTHS_IN_YEAR)
        benefit = max_(grant_standard - income, 0)
        return min_(benefit, grant_standard)
