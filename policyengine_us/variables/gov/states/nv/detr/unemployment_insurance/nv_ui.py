from policyengine_us.model_api import *


class nv_ui(Variable):
    """Annual Nevada Unemployment Insurance benefit. Implements the monetary
    eligibility tests (NRS 612.375(1)(d)), the weekly benefit amount
    (NRS 612.200, 612.340), the partial benefit reduction and the
    partial-unemployment earnings limit (NRS 612.185(1), 612.350), the
    maximum benefit amount (NRS 612.355(1)) and the 52-week benefit year
    (NRS 612.030(1)).

    The annual benefit is the weekly payable amount times the weeks paid,
    capped by the maximum benefit amount. Weeks paid are weeks_unemployed
    bounded to 0-52, the weeks of the benefit year; no waiting week is
    charged. NRS 612.355(1) entitles a person "during any benefit year to a
    total amount of benefits equal to whichever is the lesser of" 26 times
    the weekly benefit amount or one-third of base period wages. That limits
    the dollar total, not the count of weeks paid, so a partial claimant
    keeps drawing reduced payments past 26 weeks until the maximum benefit
    amount is used up or the benefit year ends; 26 enters only as the
    multiplier in the dollar cap.

    Each set of inputs describes one claim whose benefit year the simulated
    calendar year covers, with constant weekly earnings, starting from the
    full maximum benefit amount. weeks_unemployed counts weeks of
    unemployment as NRS 612.185(1) defines them, and
    nv_ui_gross_weekly_earnings is the remuneration in a representative such
    week; week-by-week earnings and work status are not modeled (see that
    variable for how averaging can change the floored total). A claim that
    runs across January 1 is not modeled: no remaining balance or prior
    payments carry from one year's run to the next, so separate runs for the
    two calendar years can together pay more than one benefit year's
    maximum benefit amount.

    Parameters are read on January 1 of the period. The maximum weekly
    benefit amount changes every July 1 (NRS 612.340(2)) and is dated at its
    true effective date, so a run uses the maximum for benefit years
    beginning January 1 through June 30 of that year: a 2026 run caps the
    weekly benefit amount at $631, even for a benefit year beginning
    July 5, 2026, which the law pays up to $657, and the $657 maximum applies
    from 2027 runs. The earliest maximum stored is the one effective
    July 1, 2024, so periods before 2025 are unsupported.

    The wage inputs are the covered wages for the base period that applies
    to the claim, including the NRS 612.025(1) switch to the four most recent
    completed quarters when a quarter of the usual base period was used in a
    previous determination; the model does not choose the base period itself.

    Not modeled: the alternate base period of the last four completed
    quarters (NRS 612.025(2)); the elected base period after temporary
    disability or rehabilitation (NRS 612.344); combined wage claims
    (NRS 612.025(3), 612.295) and interstate claims filed from another state
    with Nevada as the liable state (the model computes Nevada UI only for
    people in Nevada households); the second benefit year requalifying
    earnings of 3 times the prior weekly benefit amount and the $1-less
    weekly benefit rule (NRS 612.375(1), closing text; the qualifying tests
    in NRS 612.375(1)(d) do not depend on the weekly benefit amount, so the
    $1-less rule has no effect on these tests); registration, claim filing,
    able-and-available and reemployment-services conditions
    (NRS 612.375(1)(a)-(c), (2)); all disqualifications; the retirement
    pension offset (NRS 612.375(3)-(4)); the exclusions for self-employment,
    temporary disability and rehabilitation payments (NRS 612.185(3)); the
    wage-counting rule for new employers (NRS 612.355(2)); the details of the
    wages definition (NRS 612.190), such as the reported-tips rules; the
    coverage rules for special classes of workers in the definition of
    employment (NRS 612.065 to 612.145), such as those for service on
    American and foreign vessels and aircraft (NRS 612.070(2), 612.100); the
    NAC 612.090 categories of total, part-total and partial unemployment and
    its 30-hour rule for commission-only workers; emergency (COVID-era)
    waivers; Extended Benefits (NRS 612.377 to 612.3786) and other programs
    outside regular state UI; training and work sharing. For a week of less
    than full-time work the model applies the NRS 612.185(1) limit of 1 1/2
    times the weekly benefit amount, not the part-total threshold of
    NAC 612.090(1)(b), remuneration less than the weekly benefit amount;
    NAC 612.090(1)(c) also lists, as an alternative to earning less than the
    weekly benefit amount in (1)(c)(3), working less than customary full-time
    hours for a regular employer because of lack of full-time work in
    (1)(c)(4). No waiting week is deducted: neither NRS 612 nor NAC 612 has a
    waiting-week provision, and the U.S. DOL Comparison of State UI Laws
    (2023, Table 3-7) lists a one-week period that becomes compensable after
    the later of one week or when issues preventing payment are resolved and
    the initial payment is made. No $400 high quarter wage minimum is
    applied: DETR's claimant handbook lists one for the three-quarter route
    and DOL's Significant Provisions for both routes, but NRS 612.375 has
    none, and the $16 weekly floor of NRS 612.340(1) applies instead. No NRS
    612 section sets a dependents' allowance for regular benefits, though NRS
    612.185(1) refers to an augmented weekly benefit amount for persons with
    dependents.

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
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec025",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec030",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec350",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec355",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.detr.unemployment_insurance.duration
        weekly_payable = person("nv_ui_weekly_payable", period)
        maximum_benefit_amount = person("nv_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Nevada charges no waiting week, so every week of unemployment within
        # the benefit year is paid until the maximum benefit amount runs out.
        weeks_paid = clip(weeks_unemployed, 0, p.benefit_year_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
