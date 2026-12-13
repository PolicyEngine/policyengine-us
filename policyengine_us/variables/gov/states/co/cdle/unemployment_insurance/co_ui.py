from policyengine_us.model_api import *


class co_ui(Variable):
    """Annual Colorado regular Unemployment Insurance benefit.

    Implements monetary eligibility (§ 8-73-107(1)(e)), weekly benefit
    calculations (§ 8-73-102), partial benefits (§ 8-73-103 and
    § 8-73-107(1)(f)), and the benefit-year dollar cap (§ 8-73-104).
    The former waiting week (§ 8-73-107(1)(d)) was repealed July 7, 2025.

    Not modeled: the C.R.S. 8-70-103(1.5) alternative base period (the last
    four completed calendar quarters; Colorado has no longer base period);
    non-monetary eligibility (including the weekly hours-of-work restriction);
    disqualifications and successive benefit-year requalification (including
    the 53-week exception for overlapping base periods);
    pension, severance, workers' compensation and other offsets;
    Extended Benefits, training extensions, work sharing, seasonal
    employment restrictions and interstate/combined-wage claims.
    The model represents one benefit year, with constant weekly earnings
    and the claim beginning in the modeled year; it does not track
    individual claim weeks or claims established in prior years.
    Weekly benefit maxima start July 1, 2024, so benefit years beginning
    earlier are not supported; for claims established before the waiting
    week's repeal, the model does not deduct the waiting week.

    Microsim limitation: the wage inputs feeding this program default to
    zero and are not imputed in the national dataset, so the program is
    inert in dataset runs and produces benefits only when the inputs are
    supplied.
    """

    value_type = float
    entity = Person
    label = "Colorado unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "co_ui_monetarily_eligible"
    reference = (
        # PDF pages 1250, 1318-1320, 1325, 1333-1334.
        "https://olls.info/crs/crs2026-title-08.pdf#page=1250",
        "https://content.leg.colorado.gov/agencies/office-legislative-legal-services/notices-revisor-statutes",
    )

    def formula(person, period, parameters):
        weekly_payable = person("co_ui_weekly_payable", period)
        maximum_benefit_amount = person("co_ui_maximum_benefit_amount", period)
        p = parameters(period).gov.states.co.cdle.unemployment_insurance.mba
        weeks_paid = clip(person("weeks_unemployed", period), 0, p.benefit_year_weeks)
        # Section 8-73-104 limits the benefit balance, not the number of
        # partial-benefit payments. The full-benefit equivalent cap is 26 weeks.
        # Section 8-73-101(1) rounds even the last payment down to whole dollars.
        return np.floor(min_(weekly_payable * weeks_paid, maximum_benefit_amount))
