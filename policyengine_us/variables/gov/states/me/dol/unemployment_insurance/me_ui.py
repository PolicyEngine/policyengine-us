from policyengine_us.model_api import *


class me_ui(Variable):
    """Annual Maine regular Unemployment Insurance benefit.

    The maximum benefit amount caps regular benefits only; dependents'
    benefits are paid on top for each week a regular benefit is paid.

    Not modeled: alternate and extended base periods; the requalification
    earnings test (prior-benefit-year status is unavailable); nonmonetary
    eligibility and disqualifications; seasonal-employer limits; denials of
    benefits based on school wages between terms; offsets; prorating for days
    available; the dependents' allowance for incapacitated adult children;
    which parent filed first when both parents qualify for the allowance;
    Extended Benefits, training extensions, and work sharing.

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
        allowance = min_(person("me_ui_dependent_allowance", period), payable)
        regular = payable - allowance
        mba = person("me_ui_maximum_benefit_amount", period)
        weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        # Dependents' benefits stop once regular benefits reach the maximum
        # benefit amount, which takes ceil(MBA / weekly regular) payments.
        has_regular = regular > 0
        weeks_to_exhaust = np.ceil(mba / where(has_regular, regular, 1))
        paid_weeks = where(has_regular, min_(weeks, weeks_to_exhaust), 0)
        return min_(regular * weeks, mba) + allowance * paid_weeks
