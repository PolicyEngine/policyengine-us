from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._benefit_year_start import (
    READ_THE_START_DAY,
    leaves_waiting_week_open,
    shows_time_before_this_year,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    with_blank_start_day,
)


class mt_ui(Variable):
    documentation = """
    Annual Montana Unemployment Insurance benefit. Implements the
    qualifying-wage tests (MCA 39-51-2105), the test for a later benefit year
    (39-51-2107), the weekly benefit amount and its minimum and maximum
    (39-51-2201), the maximum benefit amount from the
    base-period-to-high-quarter ratio table (39-51-2204), the one-week unpaid
    waiting period (39-51-2104(1)(c)), and partial payments with the
    two-times-WBA earnings limit (39-51-2202, 39-51-2101(1)(b)(ii)).

    Paid weeks are not capped at the table's number of weeks: 39-51-2204
    entitles a claimant "to a total amount of benefits equal to" the weekly
    benefit amount times the weeks in the table, and DLI says partial
    benefits work "like a checking account", so a partial claimant keeps
    drawing reduced payments until the maximum benefit amount is used up.

    One claim per year. Each set of inputs describes one claim. The model takes
    the unpaid waiting week out of weeks_unemployed, except for a claim that
    served it the year before (DLI: "There is only one Waiting Week per Benefit
    Year"). mt_ui_waiting_weeks says when the model reads it so. A claim that
    continues from the year before gets only the rest of its maximum benefit
    amount.

    Weeks and earnings. weeks_unemployed counts weeks of unemployment as
    39-51-2101 defines them, including the waiting week only if
    mt_ui_waiting_weeks is 1: weeks with no work and no wages, and weeks
    of reduced hours for lack of work with wages below twice the weekly benefit
    amount. The caller applies the hours
    condition and the 40-hour rule (39-51-2101(1)(b)(i) and (2)), since
    PolicyEngine has no weekly-hours input. mt_ui_gross_weekly_earnings holds
    the countable earnings of one representative claimed week and applies to
    every paid week. Earnings up to a quarter of the weekly benefit amount
    don't lower a payment, so with uneven earnings a plain average pays too
    much. Count each paid week's earnings as at least that quarter, then enter
    the average. At a $400 weekly benefit amount, two paid weeks with $0 and
    $300 of earnings pay $700. They count as $100 and $300, and $200 in each
    week pays the same $700, while $150 in each pays $750. See
    mt_ui_gross_weekly_earnings for which pay counts and in which week.

    Wages. The wage inputs describe the claim's applicable base period: the
    standard base period or, when its wages do not qualify, the alternate base
    period of the 4 most recently completed quarters (39-51-201(2)(a) and (b)).
    The caller supplies the applicable period; the model does not choose. Base
    period wages are wages paid, as 39-51-2105 requires. Under ARM
    24.40.809(3), "If a claimant's wage records have not been received, and the
    claimant was employed by an insured employer", DLI may consider unpaid
    wages if the claimant completes "a signed, dated, and notarized affidavit"
    and provides at least one of the listed supporting documents; the model
    does not. In a 2026 run, $4,000 paid over three quarters ($2,000, $1,000
    and $1,000) plus $500 documented as unpaid in a fourth qualifies for
    nothing here; counting the unpaid wages under the model's other rules gives
    $4,104 (18 weeks at $228). PolicyEngine stores wages as float32, which
    cannot always distinguish adjacent cents above $131,072. The model reads
    each stored wage once, as its nearest whole cent, so above that amount an
    entered cent can be read as a neighbouring cent and a result on a
    duration-table line or a wage floor can move either way; an amount with a
    fraction of a cent is read at its nearest cent. _exact.py gives the bounds.

    Residence stands in for Montana employment. The model computes Montana UI
    only for people in Montana households. Section 39-51-203 primarily looks to
    whether service is localized in Montana and uses a worker's residence only
    in specified cases of service not localized in any state and of service
    outside the state under an approved employer election. The model always
    uses residence as a proxy. An otherwise eligible claimant who moves out of
    Montana after covered Montana work gets nothing here although Montana would
    pay an interstate claim, and a Montana resident whose wages were earned in
    another state gets Montana's formula here.

    Later benefit years. "An individual who received benefits during a benefit
    year shall perform services for remuneration following the initial
    separation from employment in the previous benefit year as a condition for
    receiving benefits in a second benefit year. The service must constitute
    employment as defined in 39-51-203 and 39-51-204. However, the individual
    must have earned the lesser of three-thirteenths of the individual's high
    quarter of the individual's second benefit year or six times the
    individual's weekly benefit amount of that same year" (39-51-2107). Enter
    that history in unemployment_insurance_received_in_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The defaults
    describe a first claim. Where those inputs' own notes differ from these,
    follow these for Montana. A claimant who falls short, or is marked as paid
    with wages left at zero, gets no benefits. Failing this test does not
    change mt_ui_weekly_benefit_amount.
    - Which earlier year: the last one in which Montana paid benefits, however
      long ago and even if only one partial payment. That includes a
      combined-wage claim that Montana paid (20 C.F.R. § 616.8(a)) and, as the
      model reads 5 U.S.C. §§ 8502(b) and 8521(b), benefits based on federal
      service. A year that paid nothing, or in which the claimant served only
      the unpaid waiting week, does not trigger the test. If the most recent
      year paid nothing but an older one did, look past it: mark
      unemployment_insurance_received_in_prior_benefit_year true and count pay
      from the separation behind the year that paid. The statute does not say
      which year counts when there are several, so that is the model's choice.
    - Not settled about that year, so these are the model's choices: leave out
      a year in which only another state paid, because 39-51-201(4) defines
      benefits as payments "as provided in this chapter", and count a year
      whose benefits were later repaid.
    - Amount needed: 3/13 of mt_ui_high_quarter_wages or 6 times
      mt_ui_weekly_benefit_amount (before any cut for earnings), whichever is
      less. The 3/13 is less only when high quarter wages are below 26 times
      the weekly benefit amount. The model reads the "high quarter of the
      individual's second benefit year" as the high quarter of the new claim's
      base period. We found no rule on rounding 3/13; the model rounds it up to
      a cent, because any less falls short. If the state corrects the wages
      behind the claim, enter the corrected ones, and the test moves with them;
      that is the model's reading of 39-51-2402(2).
      unemployment_insurance_prior_weekly_benefit_amount is not used.
    - First day: count work done after the job loss or cut in hours that the
      earlier claim was based on, even work done before that claim was filed.
      A cut in hours is a separation (ARM 24.40.101(35)). If there were several
      before the earlier claim, start from the first. The law does not settle
      which separation is the "initial" one, or whether it must fall inside the
      earlier benefit year, so this is the model's choice. It replaces the
      wages input's own instruction to count from the start of that year.
    - A job that never stopped: count work done in it after that separation,
      part-time work while drawing benefits included. The statute asks for
      covered work, not for a new job.
    - Pay to count: gross pay for that work in jobs that Montana's unemployment
      insurance law covers, even if not yet received, because the statute says
      "earned". Include overtime, commissions, bonuses, and holiday, vacation
      and sick pay for that work, and tips the employee documents to the
      employer for tax purposes (39-51-201(25)(a)). Count back pay to the
      extent that "the time the payment represents" (ARM 24.40.811(2)(f)) is
      after the separation. Include pay that is also in the new base period.
    - Pay to leave out: pay for work done before that separation, even if paid
      later, with severance from the job whose loss started the count;
      self-employment income; and work that 39-51-204 excludes, on the terms it
      sets, such as an independent contractor's, casual labor, commission-only
      real estate and insurance sales, and some farm, household and family
      work. Leaving out that severance, leave cashed out, or a bonus paid later
      for work before the separation is the model's choice, and leaving out
      railroad work is its reading of 39-51-2106.
    - Payments that 39-51-201(25)(b) says are not wages: an employer's payments
      for retirement or a pension under a qualified plan, for sickness or
      accident disability under a workers' compensation policy, for related
      medical or hospital costs, or for death, health and life insurance for
      the employee or immediate family included; expense reimbursements or
      allowances, as department rules set forth; a no-additional-cost service;
      wage subsidies from the federal alternative trade adjustment assistance
      program for older workers; and a salary, draw or profit distribution that
      a business pays directly to its sole proprietor, a working partner, a
      partner in a limited partnership that has filed with the secretary of
      state, or a member of a limited liability company treated as a
      partnership or sole proprietorship.
    - Payments that ARM 24.40.411 leaves out: repaid expenses that are recorded
      separately, not deducted from wages or set as a percentage of them, and
      not in place of the usual wage; a court's payments to jurors; customary
      and reasonable director's fees not paid in lieu of pay for services; and
      military differential pay to an employee called to active duty for more
      than 30 days.
    - Severance from a later covered job: not settled. Montana counts severance
      as wages (39-51-201(25)(a)(ii)), but this test asks for services. The
      model's choice is to count it.
    - Work covered only by another state's law, and federal work on a claim not
      based on it: not settled. Section 39-51-2107 names only Montana's own
      definitions of employment. But 39-51-504(4) treats wages insured by
      another state or the federal government as "wages for employment for
      benefit purposes by employers", and ARM 24.40.101(17) puts such work in
      "insured employment". The model's choice is to count both.
    - Federal civilian or military service on a claim based on it: count it, as
      the model reads 5 U.S.C. §§ 8502(b) and 8521(b). For military service,
      enter the pay and allowances in the federal schedule that § 8521(a)(2)
      describes, not actual pay or basic pay alone. Use the pay grade at the
      latest discharge or release, and the schedule that applied when the first
      claim for the new benefit year was filed.
    - Work after the new claim is filed: the statute makes this "a condition
      for receiving benefits" and sets no last day, so the model's choice is to
      count it. If later work is what meets the test, count in weeks_unemployed
      only the weeks after that. The first of them is the waiting week, because
      a week is not one "unless the individual was eligible for benefits during
      the week" (39-51-2104(1)(c)(ii)). mt_ui_waiting_weeks says whether to count
      it. Whether earlier weeks become payable is not settled.
    - A claim that fails this test still starts a benefit year, as the model
      reads 39-51-201(3), which asks only for "a valid claim". The claimant can
      return to that claim after earning enough, but cannot start another until
      that year ends, unless the claim is canceled. A claimant may ask to
      cancel within ten days of the monetary determination, or later for good
      cause (ARM 24.40.803(2) and (3)).

    Claims that continue past January 1, and later claims. For a claim that
    began the year before, enter unemployment_insurance_benefit_year_start_day
    as a negative number (see When the benefit year began). The claim then keeps
    its minimum, its maximum and its average annual wage.
    - The maximum benefit amount covers the whole benefit year (39-51-2204). The
      model takes off what the claim was paid before January 1: the amount in
      mt_ui_benefits_already_paid_reported or, if none is entered, its own
      Montana benefit for the year before, when that year is entered too and
      describes the same claim. Enter that year's start day as well, and its
      weeks_unemployed. With a blank day, nothing shows which claim that year
      describes, whatever else is entered for it. With zero weeks, it describes no
      claim either, because the zero can be a blank.
    - The waiting week counts as served by January 1 only if something shows it:
      a payment before then, or last year's inputs with a week out of work in
      which the claimant was eligible. If nothing does, the model takes the week
      this year. Count it in weeks_unemployed if mt_ui_waiting_weeks is 1, and
      enter last year's weeks_unemployed if it was served then.
    - With neither the amount paid nor last year's start day and weeks, the model
      can't tell whether the week was served or what is left of the maximum. The
      claim then gets what a blank start day would give it, but no more than its own
      amounts pay for all its weeks. The same goes for an entered payment of zero, and
      if last year's inputs give a week out of work, but no payment, and leave out
      the earlier paid benefit year. But then the claim gets no less than its own
      amounts pay after a waiting week. If last year's inputs mark the earlier paid
      benefit year and give a week out of work, but no pay since that year, the claim
      also gets what a blank start day gives. It gets no less than its own amounts pay
      after a waiting week if last year has only one week out of work. Zero pay counts
      as none entered. So if the claimant had no week out of work last year, or
      hadn't earned enough by the end of it, enter zero as the amount already paid.
      With nothing entered, or with a blank start day or zero weeks for last year, a
      claim that fails only the higher January test for a later benefit year gets
      nothing until the amount paid or last year is entered.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      describing the same earlier year, add covered pay earned since the entry
      was made, and do not mark the claim's own benefit year as an earlier one.
    - Enter mt_ui_high_quarter_wages, mt_ui_second_high_quarter_wages and
      mt_ui_base_period_wages again for the new year, all three. Unlike the
      claim history, they grow with incomes when carried over, which can raise
      the weekly benefit amount and both amounts in the test for a later
      benefit year, and change the base-period tests.
    - Enter unemployment_insurance_benefit_year_start_day again too. It does not
      carry over. Left blank, it makes a continuing claim one that begins in the
      new year, with that year's minimum and maximum and a new waiting week.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and mt_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false,
      and the earlier value is lost. That includes the claim history. So enter
      that input for all of them.
    - For a different claim, enter that claim's own history. If the claim
      described before it paid benefits, that claim's benefit year is now the
      earlier one. If it paid nothing, keep describing the last year that paid.
      Enter every history input again, with false or zero for one that does not
      apply: each keeps the last value entered. Set the history inputs to false
      and zero only if Montana paid no benefits in any earlier year.

    When the benefit year began. The minimum and maximum weekly benefit amounts
    and the average annual wage change each July 1 for benefit years commencing
    on or after that date, and a claim keeps the amounts it began with. The
    statute dates the maximum that way (39-51-2201(3)). The model reads the
    minimum and the average annual wage on the same day, because the department
    works out a claim once (39-51-2402(1)). The day is the first of the benefit
    year, the Sunday of the week in which the claim is filed (39-51-201(3)).
    Enter it in unemployment_insurance_benefit_year_start_day:
    - For a benefit year that begins in the simulated year, enter its day of
      that year. In 2026, June 28 is day 179 and has the July 2025 values ($228
      minimum, $767 maximum, $59,106.64 average annual wage). July 5 is day 186
      and has the July 2026 values ($239, $804, $61,987.12).
    - For a benefit year that began the year before, enter the number of days
      from its first day to January 1, as a negative number. One that began on
      June 7, 2026 is -208 in 2027.
    - Left blank, the day is January 1 of the simulated year.
    The July 2023 values are the first in the model, and an earlier start reads
    them too.

    With the day left blank, these claims get wrong amounts. For claims
    beginning July 5 through December 27, 2026, a 2026 run uses the July 2025
    values instead of the July 2026 values. It understates the weekly
    minimum by $11 and the maximum by $37, up to $264 and $888 over 24 full
    weeks; it pays some claims that the July 2026 floors would deny, with
    base period wages from about $4,137.47 to $4,339.09 (ratio test) or
    $29,553.32 to $30,993.55 (50% test); and at the minimum it pays nothing
    for a week with earnings of $456 to $477.99, which the $239 minimum's
    higher earnings limit would pay. The test for a later benefit year moves
    with the weekly minimum and maximum, and with the day left blank, pay in
    these ranges gets the wrong answer:
    - Claims that begin July 5 through December 27, 2026, in a 2026 run: the
      model wrongly pays a returning claimant with $1,368.00 to $1,433.99 at
      the minimum or $4,602.00 to $4,823.99 at the maximum.
    - Claims that began January 4 through June 28, 2026, in a 2027 run: the
      model wrongly refuses the same ranges. It also refuses base period wages
      in the ranges above.
    - Claims that began in January through June 2025, in a 2026 run: the model
      wrongly refuses $1,302.00 to $1,367.99 at the minimum and $4,392.00 to
      $4,601.99 at the maximum. It also wrongly refuses base period wages of
      $3,947.54 to $4,137.46 (ratio test) or $28,196.71 to $29,553.31 (50%
      test).
    A range is narrower when 3/13 of high quarter wages, or a computed weekly
    benefit amount, falls inside it.

    Source choices that change payments (register entries in
    source_conflicts/candidates.yaml):
    - The weekly benefit amount takes the greater of the 1% and 1.9%
      computations, as DLI's estimator and its 2022 presentation to the
      Legislative Audit Committee do; the statute names both without
      choosing. In the register's example the greater pays $399 a week and
      the lesser $300, $1,980 apart over 20 full weeks.
    - Qualifying wages are compared with the exact 7% and 50% floors. DLI's
      estimator rounds the floors to the nearest dollar, which can change the
      whole award for base period wages within 50 cents of a floor.
    - The weekly benefit amount is rounded down to a whole dollar, as
      39-51-2201(1) says. DLI's estimator rounds the 1% computation to the
      nearest dollar, which can raise the weekly amount by $1.
    - Partial payments keep half dollars, since 39-51-2202 rounds only the
      wages and the one-fourth disregard. DLI's partial benefit calculator
      rounds the payment to the nearest dollar, a difference of up to 50
      cents a week.
    - The minimum and maximum are the lowest whole dollar at or above 20% and
      the highest whole dollar at or below 67.5% of the average weekly wage
      ($228 and $767 from July 2025; $239 and $804 from July 2026), so a
      weekly benefit amount stays within the statutory bounds. DLI's benefits
      estimator uses $227, $238 and $805, rounded to the nearest dollar.
    - Base period wages count only wages paid (see Wages above).
    - The test for a later benefit year counts pay from a job that never
      stopped. DLI's claimant handbook asks for "a new job".
    - That test counts pay from the separation behind the earlier claim, even
      before the earlier benefit year began. A 2023 U.S. Department of Labor
      table counts from the beginning of that year, and the text above it says
      federal law requires work since then. Section 39-51-2107 does not say
      that, and the model does not check it.

    Not modeled: automatic choice between the standard and alternate base
    periods; the base period for temporary total disability (39-51-201(2)(d));
    interstate (liable-state) and combined-wage claims (39-51-201(2)(c));
    emergency waivers, such as DLI's March 2020 waiver of the waiting week;
    non-monetary eligibility (able, available and seeking work under
    39-51-2104) and all disqualifications; the one-fifth weekly reduction per
    day unavailable (39-51-2104(2)); the reduction for pensions and other
    income (39-51-2203) and other offsets such as severance and workers'
    compensation; railroad wages (39-51-2106) and the special rules for
    particular groups (39-51-2108 to 39-51-2116); Extended Benefits, additional
    training benefits and work sharing.

    Microsim limitation: the wage inputs feeding this program (base period and
    quarterly wages, weekly earnings) and the claim history inputs default to 0
    or false and are not imputed in the national dataset, so the program is
    inert in dataset runs. It pays only when the base period and quarterly wages
    are supplied through the household calculator. Weekly earnings and the claim
    history can stay at their defaults.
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
        # PDF page 7
        "https://uid.dli.mt.gov/_docs/claims-processing/claimant-handbook.pdf#page=7",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0010/0390-0510-0220-0010.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0020/section_0030/0390-0510-0020-0030.html",
        "https://news.dli.mt.gov/News/2020/03/241",
        # MCA 39-51-2101, 39-51-2105 and 39-51-2202
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0010/0390-0510-0210-0010.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0050/0390-0510-0210-0050.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0020/0390-0510-0220-0020.html",
        # The test for a later benefit year: MCA 39-51-2107, with 39-51-201,
        # -204, -504, -2106 and -2402
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0070/0390-0510-0210-0070.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0020/section_0010/0390-0510-0020-0010.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0020/section_0040/0390-0510-0020-0040.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0050/section_0040/0390-0510-0050-0040.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0060/0390-0510-0210-0060.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0240/section_0020/0390-0510-0240-0020.html",
        # ARM 24.40.101, 24.40.411, 24.40.803, 24.40.809 and 24.40.811
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/3503f07e-7d8c-4860-a2d5-a7730bff59cd",
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/a46f33c3-770f-4d32-9b8e-96c30229a807",
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/e17bdaf2-9830-41ca-9e2b-04e7136604e8",
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/81292f4b-e5e2-4bc0-a360-74855a1b7ee9",
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/5d6c2530-31a0-4cb1-9d47-e132cc088188",
        "https://uid.dli.mt.gov/_docs/claims-processing/claimant-handbook.pdf#page=9",
        "https://uid.dli.mt.gov/_docs/claims-processing/claimant-handbook.pdf#page=16",
        # U.S. DOL, 2023 Comparison of State UI Laws, Table 3-4
        "https://oui.doleta.gov/unemploy/pdf/uilawcompar/2023/monetary.pdf#page=8",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        weekly_payable = person("mt_ui_weekly_payable", period)
        # MCA 39-51-2204: the maximum is a total for the benefit year, so what the
        # claim was paid before this year comes off it.
        maximum_benefit_amount = person("mt_ui_maximum_benefit_amount", period)
        already_paid = person("mt_ui_benefits_already_paid", period)
        left_to_pay = max_(maximum_benefit_amount - already_paid, 0)
        # MCA 39-51-2104(1)(c): the first week of total unemployment in a benefit
        # year is an unpaid waiting week.
        weeks_unemployed = person("weeks_unemployed", period)
        waiting_weeks = person("mt_ui_waiting_weeks", period)
        weeks_paid = max_(weeks_unemployed - waiting_weeks, 0)
        benefit = min_(weekly_payable * weeks_paid, left_to_pay)

        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        is_unknown = start_day < 0
        if np.any(is_unknown):
            week_is_open = leaves_waiting_week_open(person, period, parameters)
            is_unknown = is_unknown & (
                week_is_open | ~shows_time_before_this_year(person, period)
            )
        if not np.any(is_unknown):
            return benefit
        # Nothing shows whether these claims served the waiting week or were paid
        # before this year. They get what a blank start day gives, held between the
        # least and the most that their own amounts can give.
        blank = with_blank_start_day(person, period, parameters, READ_THE_START_DAY)
        blank_benefit = min_(
            blank["mt_ui_weekly_payable"] * weeks_paid,
            blank["mt_ui_maximum_benefit_amount"],
        )
        most = min_(weekly_payable * weeks_unemployed, maximum_benefit_amount)
        # With zero entered as paid, or one week last year without the claim history or
        # the pay since the earlier paid year, only the waiting week is unknown.
        is_entered = person("mt_ui_benefits_already_paid_reported", period) >= 0
        least = where(is_entered | week_is_open, benefit, 0)
        return where(is_unknown, min_(max_(blank_benefit, least), most), benefit)
