from policyengine_us.model_api import *


class hi_ui(Variable):
    documentation = """
    Annual Hawaii regular Unemployment Insurance benefit for one claim.
    Implements the monetary eligibility tests (HRS § 383-29(a)(5), applied to
    the § 383-22(b) weekly benefit amount), including the test of wages since
    an earlier benefit year began, the weekly benefit amount (HRS
    § 383-22(b)), the partial benefit reduction (HRS § 383-23 and the § 383-1
    definition of unemployment), the maximum benefit amount (HRS § 383-24),
    and the unpaid waiting week (HRS § 383-29(a)(4)).

    HRS § 383-24 caps "maximum potential benefits ... in a benefit year" at
    twenty-six times the weekly benefit amount. It limits dollars, not weeks,
    so a partial claimant keeps drawing reduced payments past 26 weeks until
    that amount is used up.

    Each set of inputs describes one claim whose benefit year the simulated
    calendar year covers. Under HRS § 383-1 a benefit year begins on the
    first day of the week a new valid claim is filed and normally lasts 52
    weeks; it lasts 53 weeks if filing would overlap any quarter of the base
    year of a previously filed new claim. The claim starts from the full
    maximum benefit amount, with the same weekly earnings in every week
    claimed. weeks_unemployed counts the otherwise eligible weeks of
    unemployment, as § 383-1 defines it, claimed in that benefit year, waiting
    week included.

    Later benefit years. "[N]o otherwise eligible individual who established a
    prior benefit year under this chapter or the unemployment compensation law
    of any other state, shall be eligible to receive benefits in a succeeding
    benefit year until, during the period following the beginning of the prior
    benefit year, that individual worked in covered employment for which wages
    were paid in an amount equal to at least five times the weekly benefit
    amount established for that individual in the succeeding benefit year" (HRS
    § 383-29(a)(5)). Enter that history in
    unemployment_insurance_has_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. Where those inputs' own notes
    differ from these, follow these for Hawaii. A claimant with an earlier year
    whose wages are left at zero gets no benefits. Hawaii uses neither
    unemployment_insurance_prior_weekly_benefit_amount nor
    unemployment_insurance_wages_since_prior_benefit_year.
    - Which earlier year: one set up under the law of Hawaii, another state,
      the District of Columbia, Puerto Rico or the Virgin Islands (§ 383-1),
      however long ago, even if it paid nothing or its benefits were repaid.
      The statute does not say which year counts when there are several; using
      the one that began most recently is the model's choice. An application
      that set up no benefit year does not count. The law does not settle
      whether a claim withdrawn before it paid anything (HAR § 12-5-89(a)) left
      a benefit year; the model's choice is that it did not.
    - Weekly benefit amount: the new claim's, which the model computes in whole
      dollars, at least $5 and at most the maximum. HAR § 12-5-1 would use one
      twenty-first of high-quarter wages before rounding; the model uses the
      amount the statute sets. If the state corrects the amount, enter the
      corrected base-period wages. That the test then moves with it is the
      model's reading.
    - First day: count work from the day that year began. A Hawaii benefit year
      normally began on the Sunday of the week its claim was filed, earlier if
      the state backdated the claim for good cause, or the day after an older
      benefit year ended if the claim followed straight on from it (HAR
      § 12-5-81(b)). Another state's began on the date that state's law sets.
      The statute says "following the beginning", so counting that first day
      itself is the model's choice.
    - Wages to count: gross wages paid for work done since then in "covered
      employment". That means jobs Hawaii's unemployment insurance law covers,
      jobs with an employer that elected coverage, and federal civilian or
      military service (HAR §§ 12-5-1 and 12-5-33(a)). Include commissions,
      bonuses, tips reported to the employer and the cash value of noncash pay
      (§ 383-10), and wages that are also part of the new base period. Leave
      out pay still owed, unless it was already credited to the worker's
      account or set apart for the worker, in either case with no substantial
      restriction on when or how it is paid and no substantial condition on its
      payment (HAR § 12-5-1).
    - A job that never stopped counts, and so does part-time work while drawing
      benefits. DLIR's FAQs ask for "a new job", but the statute asks only for
      covered work.
    - Military service: enter the pay and allowances in the federal schedule
      that 5 U.S.C. § 8521(a)(2) describes, not actual pay or basic pay alone.
      Use the pay grade at the latest discharge or release, and the schedule
      that applied when the first claim for the new benefit year was filed.
      That is federal law for a claim based on that service; using it on any
      other claim is the model's choice.
    - Work covered only by another state's law: leave it out. The law does not
      settle this, so that is the model's choice. The rule's list of covered
      employment names federal service but not other states' work, and "insured
      work" means employment under Hawaii's law.
    - Other wages to leave out: pay for work done before that year began, even
      if paid later (HAR § 12-5-33(a)); self-employment income; and work that
      § 383-7 excludes, such as some farm, household and family work, unless
      the federal unemployment tax law requires its coverage (§ 383-7(b)) or
      the employer elected coverage (§ 383-77).
    - "Disability benefit payments, vacation pay, separation pay or back pay":
      leave them out "where they are not for services performed in covered
      employment" (HAR § 12-5-33(b)). Back pay for covered work done since that
      year began can count. Whether vacation or separation pay that such work
      earned counts is not settled; leaving it out is the model's choice.
    - Payments that § 383-11 says are not wages: leave them out, but only on
      the terms it sets. They are payments under a general plan or system for
      workers or their dependents on account of retirement, sickness or
      accident disability, related medical or hospital expenses, or death;
      payments on account of retirement; sickness, disability or related
      medical payments made more than six calendar months after the last month
      worked for that employer; payments to or from a tax-exempt
      retirement trust or a qualifying annuity plan, except pay to someone for
      work for the trust, which can count if that work is covered; the worker's
      Social Security tax, if the employer pays it without deducting it from
      pay; noncash pay for work outside the employer's trade or business;
      payments, other than vacation or sick pay, made after the month the
      worker turns 65 for a period in which the worker did no work for that
      employer; a former employer's payments for a period of training or
      service in the armed forces that no contract of hire requires; and
      payments under a written agreement, contract, trust arrangement or other
      instrument that covers the employer's employees generally, or a class or
      group of them, either to supplement benefits under Hawaii's unemployment
      insurance law or to provide benefits based on wages paid for excluded
      services.
    - Work after the new claim is filed counts, because the statute says
      "until" and sets no last day. If later work is what meets the test, count
      in weeks_unemployed only the weeks after that, the unpaid waiting week
      included: DLIR's claimant handbook (Rev. 12.25, page 9) says a claimant
      must "meet all eligibility requirements for the waiting week".
    - Not settled: whether a claim that fails only this test starts a benefit
      year. The statute speaks of benefits "in a succeeding benefit year". But
      HAR § 12-5-1 defines a "valid claim" as one that meets § 383-29(a)(5),
      and DLIR's employer handbook says the wages are needed "To establish a
      successive benefit year". If the state had the claimant file again after
      earning the wages, describe that newer claim, with its own base period.
      It can have a different weekly benefit amount.
    - Alternative base period: if a claimant "fails to establish a valid claim"
      under § 383-29(a)(5), the department must work the claim out again on that
      period, whose weekly benefit amount, and so the test, can be lower.
      Whether failing only this test counts as such a failure is not settled.
      The model does not choose between the two periods. It uses whichever
      one's wages are entered.
    - Failing this test does not change hi_ui_weekly_benefit_amount or
      hi_ui_maximum_benefit_amount, but the claimant is paid nothing.

    Enter unemployment_insurance_benefit_year_start_day for the later
    benefit year, counting back from January 1 for a continuing claim.
    Only the requalification test uses that date. Zero or a blank keeps
    January 1. Payment still uses this year's weekly rate, which can be
    too high. Enter only the remaining weeks in weeks_unemployed, including
    any modeled waiting week. Enter zero if the claim is exhausted.
    For a continuing partial claim the model keeps a January 1 refusal
    if opening the claim at the annual rate would more than double the
    weekly benefit due after the earnings deduction. This limits payment
    error until the model can pay at the claim rate.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own: a remaining balance, benefits already paid or a
    waiting week already served in the prior year is not modeled. The model
    charges a new waiting week and gives a new maximum benefit amount in each
    calendar year, whatever the claim has already used.
    - The claim-history inputs do carry over: a later year without its own
      values keeps the last ones entered, in the same dollars. For a continuing
      claim, keep describing the same earlier benefit year, add covered wages
      paid since the entry was made, and do not mark the claim's own benefit
      year as an earlier one.
    - Leave hi_ui_high_quarter_wages and hi_ui_base_period_wages out for the new
      year, for everyone, or enter the same amounts for all. With the claim's
      start day entered as a negative number, the model keeps last year's.
      Without it they grow with incomes, as for a new claim.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and hi_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false,
      and the earlier value is lost. That includes the claim history. So enter
      that input for all of them.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. Enter every history input again, with
      false or zero for one that does not apply: each keeps the last value
      entered. Set the history inputs to false and zero only if no benefit
      year, in Hawaii or any other state, came before.

    Maximum weekly benefit amount. The law uses the maximum for the year in
    which the benefit year began (§ 383-22(b)); the model uses the simulated
    year's. So a claim whose benefit year began in 2025 gets up to $868 a week
    in a 2026 run instead of $835. With high-quarter wages above $18,207, it is
    still wrongly refused if base-period wages are $21,710.00 to $22,567.99.
    With a 2025 start entered, the requalification test uses at most
    5 x $835 = $4,175, unless the claim keeps the January 1 result because of
    its weekly earnings, as described above. At $17,550 in the high quarter,
    26 full weeks pay
    $21,736 at $836 instead of $21,710 at $835.

    Payment parameters are read on January 1 of the simulated year. Those of the
    statutory regime that 1991 Act 68 began carry its true start date,
    January 5, 1992 (benefit years beginning after January 4, 1992), so a
    YEAR run applies them from 1993. The published maximum weekly benefit
    amount is parameterized from 2020, so 2020 is the first year with
    complete parameters.

    Not modeled: the choice of the HRS § 383-1 alternative base period and the
    § 383-29(a)(5) redetermination on it; the § 383-29.6 conditions for a
    partial claim (attachment to a regular employer, full-time worker, lack of
    full-time work); the § 383-22(b) annual derivation of the maximum weekly
    benefit amount from the state average weekly wage (only the published
    dollar amount is parameterized) and its application to payments by benefit-year start
    date rather than calendar year; non-monetary eligibility under
    § 383-29(a)(1)-(3) and (6) and § 383-29(b); disqualifications under
    § 383-30; offsets for pensions, separation pay, workers' compensation and
    temporary disability benefits; Extended Benefits, training extensions and
    work sharing; liable interstate claims, which Hawaii pays to claimants who
    move to another state (the model computes Hawaii UI only for households in
    Hawaii), and combined wages from other states, though an earlier benefit
    year on a combined-wage claim counts as an earlier year; special employment
    coverage rules, including the maritime rule in HRS § 383-3; and the
    2020-2021 emergency waiver of the waiting week. Under the Governor's
    emergency authority (the supplementary proclamation of March 16, 2020 and
    Executive Order 20-02), DLIR waived the waiting week for otherwise eligible
    claimants unemployed as a result of COVID-19, on claims beginning March 1,
    2020. In its August 31, 2021 transition notice, DLIR announced that claim
    certifications under a regular claim starting September 11, 2021 would
    again be subject to the waiting week. For claims covered by the waiver,
    the model can understate total benefits by up to one weekly payment,
    depending on the benefit-year cap.

    Microsimulation limitation: the wage inputs (high-quarter and base-period
    wages, quarters with wages, and weekly earnings) and the claim-history
    inputs default to zero or false and are not imputed in the national
    dataset, so the program is inert in dataset runs and produces nonzero
    benefits only when the wage inputs are supplied through the household
    calculator.
    """

    value_type = float
    entity = Person
    label = "Hawaii unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "hi_ui_monetarily_eligible"
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0024.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0001.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0003.htm",
        # The weekly benefit amount and partial benefits
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0022.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0023.htm",
        # The test for a later benefit year: which work and pay count
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0007.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0010.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0011.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0077.htm",
        # HAR §§ 12-5-1, 12-5-33, 12-5-81(b) and 12-5-89(a)
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=5",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=6",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=7",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=17",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=18",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=30",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=31",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=34",
        # DLIR's FAQs, employer handbook and claimant handbook (Rev. 12.25)
        "https://labor.hawaii.gov/ui/faq/",
        "https://labor.hawaii.gov/ui/files/2026/01/Flyer-FAQs_UI-2026_Rev.01.2026.pdf#page=6",
        "https://labor.hawaii.gov/ui/test-handbook-for-employers/",
        "https://labor.hawaii.gov/ui/files/2025/10/DLIR-UI-Claimant-Handbook-Rev12.25-with-BABEL.pdf#page=9",
        # The maximum weekly benefit amount by year
        "https://labor.hawaii.gov/ui/tax-rate-schedule-and-weekly-benefit-amount/",
        # Federal military pay
        "https://www.law.cornell.edu/uscode/text/5/8521",
        # The 2020-2021 waiting-week waiver
        "https://dod.hawaii.gov/hiema/supplementary-proclamation-covid-19/",
        # DLIR COVID-19 fact sheet (August 10, 2020), 7-day waiting-period waiver
        "https://web.archive.org/web/20240315042736/https://labor.hawaii.gov/wp-content/uploads/2020/08/COVID-19-Labor-Benefits-Fact-Sheet-08.10.20.pdf#page=1",
        "https://web.archive.org/web/20250623005634/https://labor.hawaii.gov/state-announces-end-of-all-federal-unemployment-insurance-and-assistance-programs/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dlir.unemployment_insurance
        weekly_payable = person("hi_ui_weekly_payable", period)
        maximum_benefit_amount = person("hi_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # HRS § 383-29(a)(4): one week of unemployment in the benefit year is
        # an unpaid waiting period.
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        # The same weekly earnings are assumed in every week claimed.
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
