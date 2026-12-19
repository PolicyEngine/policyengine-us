from policyengine_us.model_api import *


class wi_ui_max_weeks(Variable):
    """Payable weeks before the balance or standard benefit year is exhausted.

    A final week can draw the remaining balance at less than the weekly amount.
    At a reduced weekly payment, the balance can last more than 26 weeks.
    """

    value_type = int
    entity = Person
    label = "Wisconsin UI maximum payable weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = "wi_ui_monetarily_eligible"
    reference = (
        # PDF pages 2, 13, 23, 25
        "https://docs.legis.wisconsin.gov/statutes/statutes/108.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.dwd.unemployment_insurance
        weekly_payable = person("wi_ui_weekly_payable", period)
        balance = person("wi_ui_maximum_benefit_amount", period)
        weeks_to_exhaust_balance = np.ceil(balance / max_(weekly_payable, 1))
        weeks_in_benefit_year = p.duration.benefit_year_weeks - p.waiting_weeks
        return where(
            weekly_payable > 0,
            min_(weeks_to_exhaust_balance, weeks_in_benefit_year),
            0,
        )
