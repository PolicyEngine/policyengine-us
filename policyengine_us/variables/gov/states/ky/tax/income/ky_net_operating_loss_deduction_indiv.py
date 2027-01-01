from policyengine_us.model_api import *


def knol_deduction(income, older, newer, rate):
    # Schedule KNOL, Part II, Section A, lines 4-8. Only the income left
    # after the pre-2018 deduction is subject to the percentage limit.
    older_allowed = min_(older, max_(income, 0))
    newer_limit = rate * max_(income - older_allowed, 0)
    return older_allowed + min_(newer, newer_limit)


class ky_net_operating_loss_deduction_indiv(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Kentucky net operating loss deduction when filing separately"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = "https://revenue.ky.gov/Forms/Schedule%20KNOL%20(2025).pdf#page=2"

    def formula(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        older = person("ky_net_operating_loss_carryforward_before_2018", period)
        newer = person("ky_net_operating_loss_carryforward_after_2017", period)
        income = person("ky_agi", period) - person("ky_deductions_indiv", period)
        p = parameters(period).gov.states.ky.tax.income.net_operating_loss
        return filer * knol_deduction(
            income, max_(older, 0), max_(newer, 0), p.limit_rate
        )
