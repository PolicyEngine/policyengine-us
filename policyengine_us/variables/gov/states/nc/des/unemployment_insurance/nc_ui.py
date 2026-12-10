from policyengine_us.model_api import *


class nc_ui(Variable):
    """Regular North Carolina unemployment insurance for one claim.

    Not modeled: alternate and extended base periods, second benefit-year
    requalification, non-monetary eligibility (including hours or days worked
    for payroll-attached claims), disqualifications, offsets (pensions,
    severance, workers' compensation), Extended Benefits, training extensions,
    work sharing, seasonal and corporate-owner limits, combined-wage claims,
    temporary supplements, tax withholding, or the timing of individual
    payments across calendar years. Years before 2026 are not modeled and
    return zero. Weekly earnings are constant over the claimed weeks.

    Microsim limitation: wage and quarter inputs default to zero and are not
    imputed in national datasets, so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "North Carolina Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.2.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.3.html",
    )
    defined_for = "nc_ui_monetarily_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.des.unemployment_insurance
        weekly_payable = person("nc_ui_weekly_payable", period)
        max_weeks = person("nc_ui_max_weeks", period)
        maximum_benefit = person("nc_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        disaster_related = person("nc_ui_disaster_related_unemployment", period)
        waiting_weeks = where(disaster_related, 0, p.waiting_weeks)
        # G.S. 96-14.3(a): weeks "allowed to receive unemployment benefits".
        weeks_paid = clip(weeks_unemployed - waiting_weeks, 0, max_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
