from policyengine_us.model_api import *


class mi_ui(Variable):
    documentation = """
    Annual Michigan Unemployment Insurance benefit.

    Later benefit years: a claimant paid in the prior benefit year needs pay,
    for work done since that year began, of at least 5 times that year's weekly
    benefit rate (MCL 421.46(c)). Failing the test means no new benefit year,
    so no benefits. Enter that history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_wages_since_prior_benefit_year; insured wages
    entered in unemployment_insurance_insured_wages_since_prior_benefit_year
    count too. The defaults describe a first claim. A later year without its
    own values keeps the last history entered, so when the claim changes,
    enter the new claim's history or set these inputs to false and zero.
    - Prior rate: enter the full weekly benefit rate set for the prior benefit
      year, dependents included, before any cut for earnings. If it changed
      during that year, enter the last one: the state raised the rate on
      claims filed January 1 to April 1, 2025. If a correction came after that
      year ended, enter the corrected rate; the law does not settle that case,
      so this is the model's choice. A claimant marked as paid whose prior
      rate is left at zero gets no benefits.
    - Pay to include: pay for any work since the prior benefit year began, in
      any state, whether or not unemployment insurance covers the job. MCL
      421.44(1) defines remuneration as "all compensation paid for personal
      services". Bolles v Employment Security Commission, 361 Mich 378
      (1960), applied those words to self-employment in a case about weekly
      benefits. The model reads this test the same way, so include pay for
      your own services in self-employment. No decision we found applies this
      test to it, and the law does not settle whether to count that pay before
      or after business costs; the model counts whatever is entered. The
      state's 2021 web page counted only pay from "a liable employer", so it
      may refuse other pay.
    - Pay to leave out: non-cash pay, such as room and board, for farm or
      household work (MCL 421.44(1)); government pay for National Guard
      service or similar service for another state or the United States, and
      supplemental unemployment benefits from an employer's plan (MCL
      421.44(1)(a)-(b)); and pay for work done before the prior benefit year
      began. That year began on the Sunday of the week its claim took effect,
      which can be before the day of filing (Mich. Admin. Code R 421.211(1)).
    - Count pay received by the day the new claim is filed. Pay still unpaid
      21 days after its pay period ended counts as received on that 21st day.
      Back pay that an employer or legal authority assigns to particular weeks
      counts as paid in the calendar quarter of those weeks, even if it
      arrives later (MCL 421.44(1)). The law does not say how much of it
      counts in the quarter the new claim is filed; the model's choice is the
      part for weeks up to the filing day. Leave out back pay for weeks before
      the prior benefit year began, and other pay not yet received. The law
      does not name the cutoff day either; using the filing day is also the
      model's choice. Later work does not repair that claim, but a claimant
      can file again after earning enough. Then describe the later claim.
    - Only the most recent earlier benefit year is tested. The law does not
      settle whether an older paid year counts when the most recent one had no
      payment.
    - Count an earlier claim only if Michigan paid it, including a
      combined-wage claim Michigan paid. The law does not address another
      state's benefit year directly, but MCL 421.46(b) ties a benefit year to
      a claim under Michigan's act. Skip a claim another state paid: enter the
      most recent earlier Michigan benefit year, and leave
      unemployment_insurance_received_in_prior_benefit_year false if there is
      none.

    Not modeled: alternate and extended base periods, the MCL 421.46(c) bar on
    reusing base-period wages from an earlier claim that paid benefits (leave
    those wages out of the base-period inputs), non-monetary eligibility,
    disqualifications, offsets (pensions, severance, workers' compensation),
    Extended Benefits, training extensions, work sharing, flexible weeks,
    volunteer firefighter earnings exclusion, remuneration lost for reasons
    other than lack of work, or combined-wage claims. The 10-day first-payment
    review hold delays payment but does not forfeit a week, so no waiting week
    is deducted. Dependency is approximated from household structure; prior
    support history and exclusive designation of dependents at claim filing
    are not observed. Kinship is not observed: parents of the spouse,
    siblings and other tax dependents are counted under the child or parent
    tests, and a spouse with no employment income is treated as supported.
    The 2027 state average weekly wage and 2028 and later
    inflation adjustments are not yet published. Unpublished values carry forward.
    One new claim in the model
    year and constant weekly earnings are assumed.

    Microsimulation limitation: the wage, quarter and claim-history inputs
    default to 0 and are not imputed in the national dataset, so the program is
    inert in dataset runs and produces nonzero benefits only when inputs are
    supplied through the household calculator.
    """

    value_type = float
    entity = Person
    label = "Michigan unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "mi_ui_monetarily_eligible"
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-27",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-44",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-46",
    )

    def formula_2026(person, period, parameters):
        weekly_payable = person("mi_ui_weekly_payable", period)
        max_weeks = person("mi_ui_max_weeks", period)
        maximum_benefit_amount = person("mi_ui_maximum_benefit_amount", period)
        # MCL 421.27(c)(4): "balance of weeks of benefit payments is reduced by 1 week"
        weeks_paid = clip(person("weeks_unemployed", period), 0, max_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
