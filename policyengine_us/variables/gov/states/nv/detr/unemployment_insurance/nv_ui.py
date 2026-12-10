from policyengine_us.model_api import *


class nv_ui(Variable):
    """Annual Nevada Unemployment Insurance benefit. Implements the monetary
    eligibility tests (NRS 612.375(1)(d)), the weekly benefit amount
    (NRS 612.200, 612.340), the partial benefit reduction and the
    partial-unemployment earnings limit (NRS 612.185(1), 612.350), and the
    maximum benefit amount (NRS 612.355(1)).

    The annual benefit is the weekly payable amount times weeks claimed,
    capped by the maximum benefit amount. NRS 612.355(1) entitles a person
    "during any benefit year to a total amount of benefits equal to whichever
    is the lesser of" 26 times the weekly benefit amount or one-third of base
    period wages. That limits the dollar total, not the count of weeks paid,
    so a partial claimant keeps drawing reduced payments past 26 weeks until
    the maximum benefit amount is used up.

    Not modeled: the alternate base period of the last four completed
    quarters (NRS 612.025(2)); the elected base period after temporary
    disability or rehabilitation (NRS 612.344); combined wage claims
    (NRS 612.025(3), 612.295); the second benefit year requalifying earnings
    of 3 times the prior weekly benefit amount and the $1-less weekly benefit
    rule (NRS 612.375(1), closing text; the qualifying tests in
    NRS 612.375(1)(d) do not depend on the weekly benefit amount, so the
    $1-less rule has no effect on these tests); registration, claim filing,
    able-and-available and reemployment-services conditions
    (NRS 612.375(1)(a)-(c), (2)); all disqualifications; the retirement
    pension offset (NRS 612.375(3)-(4)); the exclusions for self-employment,
    temporary disability and rehabilitation payments (NRS 612.185(3)); the
    wage-counting rule for new employers (NRS 612.355(2)); the details of the
    wages definition (NRS 612.190), such as the reported-tips rules; the NAC
    612.090 categories of total, part-total and partial unemployment, which
    use earnings below the weekly benefit amount, and its 30-hour rule for
    commission-only workers (NRS 612.185(1), which sets the limit at 1 1/2
    times the weekly benefit amount, is applied instead); Extended Benefits
    (NRS 612.377 to 612.3786), training and work sharing. No waiting week is
    deducted: neither NRS 612 nor NAC 612 has a waiting-week provision, and
    the U.S. DOL Comparison of State UI Laws (2023, Table 3-7) lists a one-week
    period that becomes compensable after the later of one week or when issues
    preventing payment are resolved and the initial payment is made. No
    $400 high quarter wage minimum is applied: DETR's claimant handbook lists
    one for the three-quarter route and DOL's Significant Provisions for both
    routes, but NRS 612.375 has none, and the $16 weekly floor of
    NRS 612.340(1) applies instead. NRS 612 has no dependents' allowance for
    regular benefits. The maximum weekly benefit amount is the one in force on
    the first day of the period (NRS 612.340(2) keys it to the benefit year's
    start date), and weekly earnings are assumed the same in every week
    claimed. The earliest maximum stored is the one effective July 1, 2024,
    so periods before 2025 are unsupported.

    Microsim limitation: the wage and quarter inputs feeding this program
    (high quarter wages, base period wages, quarters with wages and weekly
    earnings) default to 0 and are not imputed in the national dataset, so
    the program is inert in dataset runs and produces nonzero benefits only
    when those inputs are supplied through the household calculator.
    """

    value_type = float
    entity = Person
    label = "Nevada unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "nv_ui_monetarily_eligible"
    reference = (
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec350",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec355",
    )

    def formula(person, period, parameters):
        weekly_payable = person("nv_ui_weekly_payable", period)
        maximum_benefit_amount = person("nv_ui_maximum_benefit_amount", period)
        # Guard against negative weeks so the benefit cannot go below zero.
        weeks_claimed = max_(person("weeks_unemployed", period), 0)
        return min_(weekly_payable * weeks_claimed, maximum_benefit_amount)
