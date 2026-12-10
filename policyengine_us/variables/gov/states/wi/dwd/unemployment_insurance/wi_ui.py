from policyengine_us.model_api import *


class wi_ui(Variable):
    """Annual Wisconsin regular Unemployment Insurance for one benefit year.

    Not modeled: alternate and extended base periods, the 53-week benefit year
    for certain consecutive claims, multiple claims or variable earnings across
    weeks, non-monetary eligibility (including the 32-hour weekly rule),
    disqualifications, special wage-credit restrictions, and the classification
    and allocation of special pay and other amounts treated as wages. The model
    also omits pension, severance and workers' compensation offsets, the
    final-payment acceleration under § 108.05(1m), Extended Benefits, training
    extensions, work sharing and tax withholding.

    Microsim limitation: the wage inputs default to 0 and are not imputed in
    the national dataset, so the program is inert in dataset runs and produces
    nonzero benefits only when qualifying inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Wisconsin Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "wi_ui_monetarily_eligible"
    reference = (
        # PDF pages 13-14, 23-25
        "https://docs.legis.wisconsin.gov/statutes/statutes/108.pdf#page=13",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.dwd.unemployment_insurance
        weekly_payable = person("wi_ui_weekly_payable", period)
        max_weeks = person("wi_ui_max_weeks", period)
        maximum_benefit_amount = person("wi_ui_maximum_benefit_amount", period)
        weeks_claimed = person("weeks_unemployed", period)
        weeks_paid = clip(weeks_claimed - p.waiting_weeks, 0, max_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
