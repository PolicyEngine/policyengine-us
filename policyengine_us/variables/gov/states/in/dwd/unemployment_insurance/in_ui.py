from policyengine_us.model_api import *


class in_ui(Variable):
    """Indiana regular Unemployment Insurance for one benefit claim.

    Not modeled
    Alternate and extended base periods, non-monetary eligibility (including
    work hours and reasons for unemployment), disqualifications, offsets
    such as pensions, severance and workers' compensation, child support
    withholding, Extended Benefits, training extensions, work sharing and
    combined-wage claims. The annual calculation uses constant earnings
    across payable weeks and treats weeks unemployed as the weeks claimed
    for one benefit period, including its waiting week.

    Microsimulation limitation
    Wage inputs default to zero and are not imputed in the national dataset,
    so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Indiana Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "in_ui_monetarily_eligible"
    reference = (
        "https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_12.pdf#page=3",
        "https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_14.pdf#page=6",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states["in"].dwd.unemployment_insurance
        weekly_payable = person("in_ui_weekly_payable", period)
        maximum_benefit_amount = person("in_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        weeks_paid = clip(weeks_unemployed - p.waiting_weeks, 0, p.mba.max_weeks)
        return min_(weeks_paid * weekly_payable, maximum_benefit_amount)
