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
    count too. The defaults describe a first claim.
    - Prior rate: enter the full weekly benefit rate set for the prior benefit
      year, dependents included, before any cut for earnings. If it changed
      during that year, enter the last one: the state raised the rate on
      claims filed January 1 to April 1, 2025. A claimant marked as paid whose
      prior rate is left at zero gets no benefits.
    - Pay to include: pay for any work since the prior benefit year began, in
      any state, whether or not unemployment insurance covers the job. MCL
      421.44(1) defines remuneration as "all compensation paid for personal
      services", and Bolles v Employment Security Commission, 361 Mich 378
      (1960), applied those words to self-employment, so include pay for your
      own services there. The law does not settle whether that is before or
      after business costs. The state's 2021 web page counted only pay from
      "a liable employer", so it may refuse other pay.
    - Pay to leave out: National Guard pay and supplemental unemployment
      benefits from an employer's plan (MCL 421.44(1)(a)-(b)), and pay for work
      done before the prior benefit year began.
    - Count pay only up to the day the new claim is filed. Later work does not
      repair that claim, but a claimant can file again after earning enough.
      Then describe the later claim.
    - Only the most recent earlier benefit year is tested. The law does not
      settle whether an older paid year counts when the most recent one had no
      payment.
    - An earlier claim counts only if Michigan paid it, including a
      combined-wage claim Michigan paid, because MCL 421.46(b) ties a benefit
      year to a claim under Michigan's act. Skip a claim another state paid:
      enter the most recent earlier Michigan benefit year, and leave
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
