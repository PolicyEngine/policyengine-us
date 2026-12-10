from policyengine_us.model_api import *


class me_ui(Variable):
    """Annual Maine regular Unemployment Insurance benefit.

    Not modeled: alternate and extended base periods; the 8-times-WBA
    requalification test (prior-benefit-year status is unavailable);
    non-monetary eligibility, disqualifications, offsets, prorating for days
    available, the partial-unemployment $100-plus-WBA earnings cap, duplicate
    dependent claims and disabled adult children; Extended Benefits, training
    extensions, and work sharing.

    Microsimulation limitation: the quarterly/base-period wage and weekly
    earnings inputs default to zero and are not imputed, so this program is
    inert in dataset runs unless users supply them.
    """

    value_type = float
    entity = Person
    label = "Maine Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "me_ui_monetarily_eligible"
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.legislature.maine.gov/statutes/26/title26sec1192-A.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance
        payable = person("me_ui_weekly_payable", period)
        weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        return min_(payable * weeks, person("me_ui_maximum_benefit_amount", period))
