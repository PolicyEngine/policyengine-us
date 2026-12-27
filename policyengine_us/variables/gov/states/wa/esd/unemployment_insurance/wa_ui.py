from policyengine_us.model_api import *


class wa_ui(Variable):
    """Annual Washington regular Unemployment Insurance benefit.

    The maximum benefit amount caps the benefit-year total. RCW 50.20.120(1)
    sets no separate limit on paid weeks, so reduced partial payments continue
    past 26 weeks until the balance runs out or the benefit year ends.

    Not modeled: alternate and extended base periods, nonmonetary eligibility
    (including work hours and availability during a claimed week),
    disqualifications including the strike-specific duration limit, pension,
    severance, and workers' compensation offsets, Extended Benefits and
    training extensions, work sharing, and combined-wage claims. Also
    excluded are federally funded waiting-week waivers, the 53-week benefit
    year for a reused base-year quarter, multiple claims, and the allocation
    of one claim across calendar years.
    Each payable week uses the same supplied weekly earnings.

    Microsimulation limitation: the wage and hours inputs default to 0 and
    are not imputed in the national dataset, so the program is inert in
    dataset runs and pays benefits only when claim inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Washington Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "wa_ui_monetarily_eligible"
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.04.030",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.010",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.120",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.130",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.esd.unemployment_insurance
        weekly_payable = person("wa_ui_weekly_payable", period)
        maximum_benefit_amount = person("wa_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Partial payments can stretch the dollar balance over more than 26
        # weeks within the benefit year.
        max_weeks = p.mba.benefit_year_weeks - p.waiting_weeks
        weeks_paid = clip(weeks_unemployed - p.waiting_weeks, 0, max_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
