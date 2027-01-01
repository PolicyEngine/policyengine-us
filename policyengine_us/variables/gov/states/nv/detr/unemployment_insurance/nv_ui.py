from policyengine_us.model_api import *


class nv_ui(Variable):
    documentation = """
    Annual Nevada Unemployment Insurance benefit. Implements the monetary
    eligibility tests (NRS 612.375(1)(d)), the test for a later benefit year
    (NRS 612.375(1), closing text), the weekly benefit amount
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
    maximum benefit amount. Only the inputs carry over (see "Later benefit
    years").

    Parameters are read on January 1 of the period. The maximum weekly
    benefit amount changes every July 1 (NRS 612.340(2)) and is dated at its
    true effective date, so a run uses the maximum for benefit years
    beginning January 1 through June 30 of that year: a 2026 run caps the
    weekly benefit amount at $631, even for a benefit year beginning
    July 5, 2026, which the law pays up to $657, and the $657 maximum applies
    from 2027 runs. A benefit year that began January 1 to June 30, 2026 and
    continues into 2027 is also capped at $657 in the 2027 run, where the law
    keeps $631. Only claimants whose high quarter wages divided by 25 come to
    more than the lower maximum are affected. The earliest maximum stored is
    the one effective July 1, 2024, so periods before 2025 are unsupported.

    The wage inputs are the covered wages for the base period that applies
    to the claim, including the NRS 612.025(1) switch to the four most recent
    completed quarters when a quarter of the usual base period was used in a
    previous determination; the model does not choose the base period itself.
    On a claim based on federal civilian or qualifying military service, they
    also include the federal wages assigned to Nevada, which count as if
    Nevada law covered them (5 U.S.C. §§ 8502(b) and 8521).

    Later benefit years. "No person may receive benefits in a benefit year
    unless, after the beginning of the next preceding benefit year during
    which the person received benefits, he or she performed service, whether or
    not in "employment" as defined in this chapter and earned remuneration for
    that service in an amount equal to not less than 3 times his or her basic
    weekly benefit amount as determined for the next preceding benefit year"
    (NRS 612.375(1)). Enter that history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_wages_since_prior_benefit_year; insured wages
    entered in unemployment_insurance_insured_wages_since_prior_benefit_year
    count too. The defaults describe a first claim. Where those inputs' own
    notes differ from these, follow these for Nevada.

    A claimant who falls short gets no benefits, and
    nv_ui_weekly_benefit_amount and nv_ui_maximum_benefit_amount show zero
    too. Those zeros are how the model works. NRS 612.030(3) calls a claim
    valid once the paragraph (d) wages have been paid, so on its text the new
    benefit year still starts.
    - Which earlier year: the last one that paid benefits under Nevada's law,
      a combined-wage claim that Nevada paid included (NRS 612.030(2) and
      NAC 612.410(1)). One partial payment is enough. If the most recent year
      paid nothing but an older one did, look past it: mark
      unemployment_insurance_received_in_prior_benefit_year true, enter the
      older year's weekly benefit amount and count pay from its start. That is
      the model's reading of "during which the person received benefits"; we
      found no decision on it. Leaving out a year under another state's law is
      the model's reading of NRS 612.035, which defines benefits as payments
      "as provided in this chapter". Not settled: a combined-wage claim, partly
      on Nevada wages, that another state paid; and a year whose benefits were
      all paid after it ended or were later repaid. The model tests any year
      marked as paid.
    - Prior weekly benefit amount: the full amount the state set for that
      year, not a payment reduced for earnings and not the new claim's amount.
      The chapter does not define "basic". The model reads it as the amount
      before any addition for dependents, which Nevada does not pay. Enter the
      amount as last corrected (NRS 612.465(1)). If the correction came after
      the new claim was decided, or that year had more than one weekly amount,
      the law does not settle which applies; using the last one is the model's
      choice. If you leave the prior
      amount at zero, the test uses the highest weekly maximum in force
      before this calendar year. Enter the actual amount if pay falls short, or
      if the claim began last year and
      unemployment_insurance_benefit_year_start_day is negative. Such a claim
      gets nothing without it, because the claim may have used up its benefits.
    - Pay to count: pay for any work done since that year began, in any state,
      whether or not unemployment insurance covers the job. Include federal
      work, part-time work while drawing benefits, a job that began before
      that year, and pay that is also in the new base period. The rule says
      "earned", so include pay not yet received. The chapter does not define
      remuneration, but NRS 612.190(1) names commissions, bonuses, reported
      tips and noncash pay in defining wages, so include them, noncash pay at
      its cash value. Counting railroad pay is the model's reading:
      NRS 612.335(1) keeps it out of the base-period tests and the maximum
      benefit amount, and does not name this test.
    - First day: normally the Sunday of the week that year's claim was filed.
      NAC 612.110(1) can set a later Sunday, or one up to two weeks earlier.
    - Self-employment: include pay for your own services, as a contractor for
      example. That is the model's reading of a rule that also counts service
      that is not "employment". Not settled: other business profit, and
      whether pay counts before or after costs.
    - Pay to leave out: pay for work done before that year began, even if paid
      later, and, as the model reads "earned remuneration for that service",
      payments that are not for work, such as pensions and unemployment
      benefits. NRS 612.190(3) lists payments that are not "wages". This rule
      says "remuneration" instead, so that list does not by its terms limit
      the test.
    - Tips reported after the deadline in NRS 612.190(1)(b): leave them out of
      both pay inputs. They "may not be included or used in any claim for
      benefits".
    - Not settled: back pay for time not worked, and how much severance, pay in
      lieu of notice or vacation pay counts as earned by work since that year
      began. The model counts whatever is entered. Final pay and back pay for
      work done since that year began do count.
    - Military service: enter the pay and allowances in the federal schedule
      that 5 U.S.C. § 8521(a)(2) describes, not actual pay or basic pay alone.
      Use the pay grade at the latest discharge or release, and the schedule
      that applied when the first claim for the new benefit year was filed. On
      a claim not based on that service, using the schedule is the model's
      choice.
    - Work after the new claim is filed: the rule limits when a person "may
      receive benefits" and sets no end date, so the model counts later work.
      We found no decision on that. If later work is what meets the test,
      count in weeks_unemployed only the weeks from then on. Whether the
      earlier weeks become payable is not settled; leaving them out is the
      model's choice.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      add to the total any pay earned after the entry was made, and do not
      mark the claim's own benefit year as an earlier one. Enter
      its start day as a negative number. The model then keeps last year's
      nv_ui_high_quarter_wages and nv_ui_base_period_wages, if the new year has
      no entry for them. Without that day they grow with incomes, as for a new
      claim. Enter nv_ui_gross_weekly_earnings again, which grows with incomes
      too, and that year's own weeks_unemployed.
      Whatever the claim has already used, the model gives a new maximum
      benefit amount and up to 52 weeks in each calendar year, and it applies
      that year's maximum weekly benefit amount.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.
    - For a different claim, enter that claim's own history. If the claim you
      described before this one paid benefits, that claim's benefit year is
      now the earlier one. Enter every history input again, with false or zero
      for one that does not apply: each keeps the last value entered. Set the
      history inputs to false and zero only if no earlier year paid benefits
      under Nevada's law.

    Not modeled: the alternate base period of the last four completed
    quarters (NRS 612.025(2)); the elected base period after temporary
    disability or rehabilitation (NRS 612.344); combined wage claims
    (NRS 612.025(3), 612.295) and interstate claims filed from another state
    with Nevada as the liable state (the model computes Nevada UI only for
    people in Nevada households); the $1-less weekly benefit rule
    (NRS 612.375(1), closing text; the qualifying tests in
    NRS 612.375(1)(d) do not depend on the weekly benefit amount, and the test
    for a later benefit year uses the earlier year's amount as the state set
    it, so the $1-less rule has no effect on these tests); registration, claim
    filing, able-and-available and reemployment-services conditions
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
    when those inputs are supplied through the household calculator. The
    claim-history inputs default to a first claim and are not imputed either.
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
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec185",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec200",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec340",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec350",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec355",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375",
        "https://www.leg.state.nv.us/NAC/NAC-612.html#NAC612Sec090",
        # Claimant handbook (updated May 2025), section 7.2, PDF page 7
        "https://web.archive.org/web/20250815135603id_/https://detr.nv.gov/content/media/DETR_250032_001_Claimant_Handbook_EN_v2_F.pdf#page=7",
        # U.S. DOL, Significant Provisions, July 2026, PDF page 4
        "https://oui.doleta.gov/unemploy/content/sigpros/2020-2029/July2026.pdf#page=4",
        # Later benefit years
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec035",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec190",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec335",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec465",
        "https://www.leg.state.nv.us/NAC/NAC-612.html#NAC612Sec110",
        "https://www.leg.state.nv.us/NAC/NAC-612.html#NAC612Sec410",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.detr.unemployment_insurance.duration
        weekly_payable = person("nv_ui_weekly_payable", period)
        maximum_benefit_amount = person("nv_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Count up to 52 weeks of unemployment without deducting a waiting
        # week.
        weeks_paid = clip(weeks_unemployed, 0, p.benefit_year_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
