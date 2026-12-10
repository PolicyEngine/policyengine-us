from policyengine_us.model_api import *


class az_ui(Variable):
    """Annual Arizona regular Unemployment Insurance benefit.

    Not modeled: alternate and extended base periods, non-monetary eligibility,
    disqualifications, subsequent-benefit-year requalification, offsets
    (including pensions, severance and workers' compensation), Extended
    Benefits, training extensions, work sharing and combined-wage claims.
    The annual calculation assumes one benefit year and constant weekly
    earnings. It applies the full-benefit week limit to claimed weeks after
    the unpaid waiting week, so it omits additional weeks that partial
    benefits can fund. One determination date sets the duration tier for all
    modeled weeks, without tracking mid-spell redeterminations.

    Microsimulation limitation: the wage inputs default to 0 and are not
    imputed in the national dataset, so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Arizona Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "az_ui_monetarily_eligible"
    reference = (
        "https://www.azleg.gov/ars/23/00771.htm",
        "https://www.azleg.gov/ars/23/00779.htm",
        "https://www.azleg.gov/ars/23/00780.htm",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.az.des.unemployment_insurance
        weeks_unemployed = person("weeks_unemployed", period)
        max_weeks = person("az_ui_max_weeks", period)
        weekly_payable = person("az_ui_weekly_payable", period)
        maximum_benefit_amount = person("az_ui_maximum_benefit_amount", period)
        weeks_paid = clip(weeks_unemployed - p.waiting_weeks, 0, max_weeks)
        return min_(weeks_paid * weekly_payable, maximum_benefit_amount)
