from policyengine_us.model_api import *


class ma_ui(Variable):
    """Annual Massachusetts regular Unemployment Insurance benefit.

    Not modeled: alternate and extended base periods, consecutive-benefit-year
    requalification, non-monetary eligibility, disqualifications, pension,
    severance and workers' compensation offsets, Extended Benefits and the
    related suspension of regular benefits, training extensions, work sharing,
    combined-wage and interstate claims, and the initial-claims-volume trigger.
    The dependency calculation approximates support from household and wage
    data. It omits court-ordered support and adoptions or guardianships without
    a household link, emancipation, and mid-claim changes and transfers.
    The annual model represents an ordinary 52-week benefit year with a single
    weekly earnings input and the requested 26- or 30-week payment limit.
    Claim administration, multiple spells with different earnings, and extra
    calendar weeks when partially unemployed are outside this calculation.

    The wage inputs default to 0 and are not imputed in the national dataset,
    so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Massachusetts unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ma_ui_monetarily_eligible"
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section23",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section29",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section30",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ma.dua.unemployment_insurance
        weekly_payable = person("ma_ui_weekly_payable", period)
        max_weeks = person("ma_ui_max_weeks", period)
        maximum_benefit = person("ma_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        weeks_paid = clip(weeks_unemployed - p.duration.waiting_weeks, 0, max_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
