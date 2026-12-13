from policyengine_us.model_api import *


class or_ui(Variable):
    """Annual Oregon regular Unemployment Insurance benefit.

    Wage and hour inputs describe the applicable base year. The model does
    not choose between the standard, alternate (ORS 657.173) and extended
    (ORS 657.170) base years or apply the ORS 657.170(3) limit on benefits
    from earlier wages.

    Other exclusions include non-monetary eligibility, disqualifications,
    pension, severance, workers' compensation, holiday, vacation and back-pay
    offsets, reserve-drill-pay treatment, Extended Benefits and training
    extensions, work sharing, gubernatorial waiting-week waivers, irregular
    pay allocation and benefit-year timing within a calendar year.
    No dependents' allowance exists in the reviewed provisions.

    Microsimulation limitation: the wage, hour, preceding-claim, and weekly
    earnings inputs default to 0 and are not imputed, so this program is inert
    in dataset runs unless those inputs are supplied through the calculator.
    """

    value_type = float
    entity = Person
    label = "Oregon Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "or_ui_monetarily_eligible"
    reference = (
        "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html",
        "https://unemployment.oregon.gov/wba",
        "https://unemployment.oregon.gov/uploads/docs/UIPUB350-EN.pdf#page=14",
    )

    def formula(person, period, parameters):
        p = getattr(parameters(period).gov.states, "or").oed.unemployment_insurance
        payable = person("or_ui_weekly_payable", period)
        weeks_claimed = max_(person("weeks_unemployed", period), 0)
        weeks_paid = max_(weeks_claimed - p.waiting_weeks, 0)
        mba = person("or_ui_maximum_benefit_amount", period)
        # ORS 657.150(5) caps benefit-year dollars, not the number of paid weeks.
        return min_(payable * weeks_paid, mba)
