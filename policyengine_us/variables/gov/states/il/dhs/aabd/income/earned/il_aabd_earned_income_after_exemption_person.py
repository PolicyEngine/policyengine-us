from policyengine_us.model_api import *


def earned_income_after_disregards(earnings, flat_disregard, blind, exemption):
    income_after_flat_disregard = max_(earnings - flat_disregard, 0)
    earned_disregard = where(
        blind,
        exemption.blind.calc(income_after_flat_disregard),
        exemption.elderly_or_disabled.calc(income_after_flat_disregard),
    )
    return income_after_flat_disregard - earned_disregard


class il_aabd_earned_income_after_exemption_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Illinois Aid to the Aged, Blind or Disabled (AABD) earned income after exemption per person"
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=57230",
        "https://www.dhs.state.il.us/page.aspx?item=15381",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.dhs.aabd.income.exemption
        gross_earned_income = person("il_aabd_gross_earned_income", period)
        expense_exemption = person("il_aabd_expense_exemption_person", period)
        flat_disregard = person(
            "il_aabd_flat_exemption_excess_over_unearned_income", period
        )
        income_after_disregards = earned_income_after_disregards(
            gross_earned_income, flat_disregard, person("is_blind", period), p
        )
        return max_(income_after_disregards - expense_exemption, 0)
