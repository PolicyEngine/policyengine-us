from policyengine_us.model_api import *


def earnings_after_schedule(person, period, blind, exemption):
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
    return apply_earnings_schedule(earnings, profits, expenses, care, blind, exemption)


def apply_earnings_schedule(
    earnings, profits, expenses, care, blind, exemption, factor=1
):
    profit_expenses = min_(
        max_(profits, 0), where(profits >= earnings, expenses, min_(care, expenses))
    )
    wage_expenses = expenses - profit_expenses
    # Sections 113.120(b) and 120.362(b) use gross wages and net profits.
    basis = max_(earnings - profit_expenses, 0)
    disregard = where(
        blind,
        exemption.blind.calc(basis, factor=factor),
        exemption.elderly_or_disabled.calc(basis, factor=factor),
    )
    return basis - disregard, wage_expenses


def countable_earnings(person, period, flat_disregard, blind, exemption):
    remaining, wage_expenses = earnings_after_schedule(person, period, blind, exemption)
    return max_(remaining - flat_disregard - wage_expenses, 0)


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
