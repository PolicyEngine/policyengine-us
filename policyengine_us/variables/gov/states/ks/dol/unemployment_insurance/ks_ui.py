from policyengine_us.model_api import *


class ks_ui(Variable):
    """Annual Kansas regular Unemployment Insurance benefit.

    Not modeled: alternative base periods; the eight-times-WBA subsequent-year
    requalification test (prior-claim history is unavailable); waiting-week
    waivers for specified closures; non-monetary eligibility; disqualifications;
    pension, severance, separation-pay and workers' compensation offsets;
    Extended Benefits and training extensions; shared work; and benefit-year
    timing. Kansas has no dependent allowance.

    Microsimulation limitation: wage, quarter, weekly-earnings, and weeks-
    unemployed inputs default to 0 and are not imputed, so this program is
    inert in dataset runs unless calculator users supply those inputs.
    """

    value_type = float
    entity = Person
    label = "Kansas Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ks_ui_monetarily_eligible"
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance
        weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        # § 44-704(j) expressly limits the count of benefit weeks.
        weeks_paid = min_(weeks, person("ks_ui_max_weeks", period))
        payable = person("ks_ui_weekly_payable", period)
        mba = person("ks_ui_maximum_benefit_amount", period)
        return min_(weeks_paid * payable, mba)
