from policyengine_us.model_api import *


class la_ui(Variable):
    """Louisiana regular Unemployment Insurance.

    Louisiana has one base period of four quarters (R.S. 23:1472(4)) and no
    alternative or extended base period.

    Not modeled: non-monetary eligibility;
    disqualifications; pension, severance, and workers' compensation offsets;
    Extended Benefits and training extensions; work sharing; wage-definition
    exclusions; the average-weekly-wage cap (source amount unavailable); and
    claim-date-specific selection between 2026's pre- and post-August partial
    benefit rules and January/July duration determinations. Annual values use
    the partial benefit rule in force in August and the duration for claims
    filed in July. Parameters start in 2025; earlier years are not modeled.

    Microsimulation limitation: wage and quarter inputs default to 0 and are
    not imputed, so this program is inert in dataset runs unless users provide
    the direct claimant inputs through the household calculator.
    """

    value_type = float
    entity = Person
    label = "Louisiana Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "la_ui_monetarily_eligible"
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83608",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83614",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.lwc.unemployment_insurance
        weekly = person("la_ui_weekly_payable", period)
        weeks = person("weeks_unemployed", period)
        mba = person("la_ui_maximum_benefit_amount", period)
        weeks_paid = max_(weeks - p.waiting_weeks, 0)
        # R.S. 23:1595(A) permits partial claimants to receive checks beyond the
        # initially computed week count, so only the dollar MBA caps benefits.
        return min_(weekly * weeks_paid, mba)
