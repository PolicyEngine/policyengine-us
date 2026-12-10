from policyengine_us.model_api import *


class mt_ui(Variable):
    """Annual Montana Unemployment Insurance benefit. Implements the
    qualifying-wage tests (MCA 39-51-2105), the weekly benefit amount and its
    minimum and maximum (39-51-2201), the maximum benefit amount from the
    base-period-to-high-quarter ratio table (39-51-2204), the one-week unpaid
    waiting period (39-51-2104(1)(c)), and partial payments with the
    two-times-WBA earnings limit (39-51-2202, 39-51-2101(1)(b)(ii)).

    Paid weeks are not capped at the table's number of weeks: 39-51-2204
    entitles a claimant "to a total amount of benefits equal to" the weekly
    benefit amount times the weeks in the table, and DLI says partial
    benefits work "like a checking account", so a partial claimant keeps
    drawing reduced payments until the maximum benefit amount is used up.

    Not modeled: the alternative base period (39-51-201(2)(b)), the base
    period for temporary total disability (39-51-201(2)(d)) and combined-wage
    claims (39-51-201(2)(c)); non-monetary eligibility (able, available and
    seeking work under 39-51-2104) and all disqualifications; the one-fifth
    weekly reduction per day unavailable (39-51-2104(2)); the reduced-hours
    condition and the 40-hour rule for partial unemployment
    (39-51-2101(1)(b)(i) and (2)), since PolicyEngine has no weekly-hours
    input; the requalifying earnings for a second benefit year (39-51-2107);
    the reduction for pensions and other income (39-51-2203) and other
    offsets such as severance and workers' compensation; railroad wages
    (39-51-2106) and the special rules for particular groups (39-51-2108 to
    39-51-2116); Extended Benefits, additional training benefits and work
    sharing. The weekly earnings input is assumed constant across all payable
    weeks, and all weeks claimed are assumed to fall in one benefit year.
    The minimum and maximum weekly benefit amounts and the average annual
    wage change each July 1 for new benefit years; a YEAR period uses the
    values in force on January 1, which apply to benefit years that began the
    previous July 1.

    Microsim limitation: the wage inputs feeding this program (base period
    and quarterly wages, weekly earnings) default to 0 and are not imputed in
    the national dataset, so the program is inert in dataset runs and
    produces nonzero benefits only when those inputs are supplied through the
    household calculator.
    """

    value_type = float
    entity = Person
    label = "Montana Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "mt_ui_monetarily_eligible"
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0040/0390-0510-0220-0040.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0040/0390-0510-0210-0040.html",
        "https://uid.dli.mt.gov/claimants/partial-benefit-calculator",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.dli.unemployment_insurance
        weekly_payable = person("mt_ui_weekly_payable", period)
        maximum_benefit_amount = person("mt_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # MCA 39-51-2104(1)(c): the first week of total unemployment is an
        # unpaid waiting week.
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
