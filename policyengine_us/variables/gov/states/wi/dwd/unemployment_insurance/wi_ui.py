from policyengine_us.model_api import *


class wi_ui(Variable):
    """Annual Wisconsin regular Unemployment Insurance for one benefit year.

    Each claimed week after the waiting week is paid through the end of the
    52-week benefit year. The maximum benefit amount under § 108.06(1) caps the
    dollar total, not the number of weeks, so reduced partial payments continue
    past 26 weeks until that balance is paid or the benefit year ends.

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
        # PDF pages 2, 13-14, 23-25
        "https://docs.legis.wisconsin.gov/statutes/statutes/108.pdf#page=13",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.dwd.unemployment_insurance
        weekly_payable = person("wi_ui_weekly_payable", period)
        maximum_benefit_amount = person("wi_ui_maximum_benefit_amount", period)
        weeks_claimed = person("weeks_unemployed", period)
        # § 108.06(1) limits "total benefits" in dollars; only the benefit
        # year (§§ 108.02(5), 108.06(2)(c)) limits the weeks paid.
        benefit_year_paid_weeks = p.duration.benefit_year_weeks - p.waiting_weeks
        weeks_paid = clip(weeks_claimed - p.waiting_weeks, 0, benefit_year_paid_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
