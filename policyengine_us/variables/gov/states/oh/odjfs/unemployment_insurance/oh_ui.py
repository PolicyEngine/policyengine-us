from policyengine_us.model_api import *


class oh_ui(Variable):
    """Annual Ohio regular Unemployment Insurance benefits under ORC
    4141.01, 4141.29 and 4141.30, assuming one initial benefit-year claim.

    Not modeled: alternate and extended base periods, repeat-benefit-year
    requalification, non-monetary eligibility (including separation,
    availability and work search), disqualifications, offsets (including
    pensions, severance and workers' compensation), Extended Benefits,
    training extensions, work sharing, interstate and combined-wage claims,
    seasonal employment and claim processing. Dependency status uses annual
    household data as a proxy for actual parentage, majority support and
    income during the preceding 90 days, cohabitation at claim establishment
    and overlapping benefit years. Spousal income excludes transfers.
    Partial earnings are held constant across claimed weeks. The ORC
    4141.30(D) dollar maximum governs duration: it caps total benefits in
    the benefit year "whether for partial or total unemployment, or both",
    so reduced partial payments continue past the full-benefit-equivalent
    number of weeks until that maximum is exhausted.
    The annual period uses the parameters in force at its start as a
    proxy for the benefit-year start; within-year filing dates and
    claims that span calendar years are not modeled.

    Microsimulation limitation: the base-period wage, qualifying-week and
    weekly earnings inputs default to 0 and are not imputed in national
    datasets, so the program is inert in dataset runs and produces nonzero
    benefits only when those inputs are supplied in the household calculator.
    """

    value_type = float
    entity = Person
    label = "Ohio unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "oh_ui_monetarily_eligible"
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-4141.01",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.29",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.30",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.unemployment_insurance
        weekly_payable = person("oh_ui_weekly_payable", period)
        maximum_benefit = person("oh_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # ORC 4141.30(D) limits total benefits in dollars, not weeks; the
        # annual period stands in for the 52-week benefit year.
        weeks_paid = max_(weeks_unemployed - p.duration.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
