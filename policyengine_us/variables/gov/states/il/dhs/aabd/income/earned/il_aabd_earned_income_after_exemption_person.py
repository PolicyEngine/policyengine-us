from policyengine_us.model_api import *


def earned_income_after_disregards(earnings, flat_disregard, blind, exemption):
    income_after_flat_disregard = max_(earnings - flat_disregard, 0)
    earned_disregard = where(
        blind,
        exemption.blind.calc(income_after_flat_disregard),
        exemption.elderly_or_disabled.calc(income_after_flat_disregard),
    )
    return income_after_flat_disregard - earned_disregard


def countable_earnings(person, period, flat_disregard, blind, exemption):
    earnings = person("il_aabd_gross_earned_income", period)
    expenses = person("il_aabd_expense_exemption_person", period)
    # Sections 113.131(d) and 113.133(d)-(e) apply the schedule to net
    # profits. With mixed income, reserve wage withholding for the last
    # step and apply recognized care to profits up to the amount earned.
    profits = add(
        person,
        period,
        ["self_employment_income", "sstb_self_employment_income", "rental_income"],
    )
    care = person("il_aabd_child_care_expense_exemption", period)
    profit_expenses = min_(
        max_(profits, 0), where(profits >= earnings, expenses, min_(care, expenses))
    )
    wage_expenses = expenses - profit_expenses
    after_flat = max_(earnings - profit_expenses - flat_disregard, 0)
    disregard = where(
        blind,
        exemption.blind.calc(after_flat),
        exemption.elderly_or_disabled.calc(after_flat),
    )
    return max_(after_flat - disregard - wage_expenses, 0)


class il_aabd_earned_income_after_exemption_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Illinois Aid to the Aged, Blind or Disabled (AABD) earned income after exemption per person"
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.120",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.125",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.131",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.133",
        "https://www.dhs.state.il.us/page.aspx?item=57230",
        "https://www.dhs.state.il.us/page.aspx?item=15381",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.dhs.aabd.income.exemption
        flat_disregard = person(
            "il_aabd_flat_exemption_excess_over_unearned_income", period
        )
        return countable_earnings(
            person, period, flat_disregard, person("is_blind", period), p
        )
