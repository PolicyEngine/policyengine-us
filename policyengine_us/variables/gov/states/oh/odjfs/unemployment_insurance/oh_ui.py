from policyengine_us.model_api import *


class oh_ui(Variable):
    documentation = """
    Annual Ohio regular Unemployment Insurance benefits under ORC 4141.01,
    4141.29 and 4141.30.

    Each set of inputs describes one claim, first or later, whose benefit year
    the simulated calendar year covers. Dependency status uses annual household
    data as a proxy for actual parentage, majority support and income during
    the preceding 90 days, cohabitation at claim establishment and overlapping
    benefit years. Spousal income excludes transfers. Partial earnings are held
    constant across claimed weeks. The ORC 4141.30(D) dollar maximum governs
    duration: it caps total benefits in the benefit year "whether for partial
    or total unemployment, or both", so reduced partial payments continue past
    the full-benefit-equivalent number of weeks until that maximum is
    exhausted.

    Later benefit years. After an earlier benefit year, a new application
    "shall not be considered valid unless the individual has had employment in
    six weeks that is subject to this chapter or the unemployment compensation
    act of another state, or the United States, and has, since the beginning of
    the individual's previous benefit year, in the employment earned three
    times the average weekly wage determined for the previous benefit year"
    (ORC 4141.01(R)(1)). A claimant who lacks either the weeks or the pay gets
    no benefits. Enter that history in
    unemployment_insurance_has_prior_benefit_year,
    oh_ui_prior_average_weekly_wage,
    unemployment_insurance_insured_weeks_since_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. A claimant with an earlier year
    who leaves the prior wage, the weeks or the pay at zero gets no benefits.
    Where the shared inputs' own notes differ from these, follow these for
    Ohio.
    - The earlier year must be over. A new benefit year begins only "after the
      termination of the individual's last preceding benefit year" (ORC
      4141.01(R)(1)), which lasts 52 weeks. The model has no claim dates, so
      it assumes this. Work done during that year counts toward the test, but
      meeting the test does not end the year early.
    - Which earlier year: the latest one Ohio set up before this claim, however
      long ago, including one on a combined-wage claim that Ohio allowed. Count
      it even if it paid nothing or its benefits were later repaid, and do not
      look past it to an older year that paid. The law speaks of the "last
      preceding benefit year" and does not mention payment. An application that
      the Ohio Department of Job and Family Services (ODJFS) found not valid
      set up no year.
    - Not settled about that year: whether one under another state's law
      counts. ORC 4141.01(R)(1) says the benefit year of a combined-wage claim
      is the one set by the law of the state that allowed it, but we found no
      source that says how Ohio would then find the average weekly wage.
      Leaving out every other state's year is the model's choice.
    - Also not settled: whether a year still counts after the state cancels the
      claimant's benefit rights for fraud in the application (ORC
      4141.35(A)(1)), or after the claimant withdraws a combined-wage claim (20
      CFR 616.7(d)). There the model follows what is marked.
    - Prior average weekly wage: the claimant's own, as Ohio last determined it
      for that year, in whole dollars. It is not the statewide average, the new
      claim's average or the weekly benefit amount. Ohio does not use
      unemployment_insurance_prior_weekly_benefit_amount. If ODJFS corrected
      the determination, enter the corrected wage, because a correction "shall
      take precedence over and void the prior determination" (ORC 4141.28(G)).
      If it came after the new claim was decided, the law does not settle which
      wage applies; the model's choice is the corrected one.
    - First day: count work from the Sunday that began that year. It is
      normally the Sunday of the week the claim was filed, or an earlier one if
      ODJFS backdated the claim.
    - Weeks to count: each different calendar week since then, Sunday to
      Saturday, in which the claimant did covered work. They need not be in a
      row, and the law sets no minimum hours or pay for a week.
    - Covered work: a job under the unemployment insurance law of Ohio, any
      other state (including the District of Columbia, Puerto Rico and the
      Virgin Islands) or the federal government. Federal civilian work counts,
      whatever the new claim is based on. So does military service that
      qualifies under 5 U.S.C. 8521(a)(1), as the model reads the law.
    - Pay to count: gross pay for that work, even if not yet received. Include
      part-time work while drawing benefits, commissions, bonuses, tips
      reported to the employer, pay that is also in the new base period and,
      except for farm or household work, the cash value of noncash pay (ORC
      4141.01(H)(1)). Do not stop at the $9,000 taxable wage limit.
    - A part-time job that never stopped: count it. The law asks for employment
      and pay since that year began, not for a new job.
    - Pay without work is not settled. The model's choice is to leave out pay
      in lieu of notice, separation, vacation, holiday and sick pay, and back
      pay for a dismissal, along with weeks that held nothing else. For this
      test, "employment" means "the performance of services for which
      remuneration is payable" (ORC 4141.01(R)(1)), and ODJFS says "Only wages
      from actual work performed may be used". But ORC 4141.31(A) treats
      notice, separation, vacation and holiday pay that is allocated to weeks
      as remuneration for establishing "a benefit year". And a state appeals
      court let through a worker who had won reinstatement but had not gone
      back or been paid, because he should never have been dismissed
      (2007-Ohio-4986). It reasoned about base-period weeks. A final paycheck,
      commission or bonus for work since that year began still counts.
    - Work to leave out: work done before that Sunday, even if paid later;
      self-employment; and work that no unemployment insurance law covers,
      which can include work for a church, a spouse or a son or daughter, work
      under 18 for a parent, work for the school one attends, casual work, and
      insurance sales paid only by commission (ORC 4141.01(B)(3)).
    - Payments that ORC 4141.01(H)(1) says are not remuneration: the worker's
      Social Security tax, if the employer pays it without deducting it; and
      those in 26 U.S.C. 3306(b)(2) to (20). These are, broadly, employer-plan
      payments for medical or hospital costs, for death, or for sickness or
      accident disability, the last only under a workers' compensation law if
      paid to the worker or dependents; sickness, disability or medical
      payments made more than six calendar months after the last month worked;
      an employer's own payments to certain retirement and cafeteria plans;
      plan payments when a job ends because of death or retirement for
      disability, unless they would have been paid anyway; state unemployment
      contributions that an employer pays for a farm or household worker;
      noncash pay for farm work or for work outside the employer's trade or
      business; deductible moving expenses; payments to a survivor or estate
      after the year of death; stock from an incentive option or employee
      purchase plan; and fringe benefits, meals and lodging, and health
      savings, education and dependent-care help that federal income tax
      excludes. Pay that a worker puts into a 403(b) plan under a salary
      reduction agreement still counts.
    - Military pay: enter the pay and allowances in the federal schedule that 5
      U.S.C. 8521(a)(2) describes, not actual pay or basic pay alone. Use the
      pay grade at the latest discharge or release, and the schedule that
      applied when the first claim for the new benefit year was filed. Using it
      for this test is the model's reading.
    - A bonus or commission for work both before and after that Sunday: we
      found no rule on how to divide it. The model counts whatever is entered.
    - Very large amounts: PolicyEngine stores dollars to about seven digits,
      so above roughly $262,000 of pay a shortfall of a cent can be missed.
    - Also not settled: railroad work, work in Canada, and military drill and
      reserve pay. The model counts whatever is entered.
    - Work after the new application is filed does not count toward it. The law
      asks what the claimant "has had" and "has" earned. Whether work earlier
      in the week of filing counts is not settled; the model's choice is to
      count up to the day of filing, even if ODJFS backdates the claim.
    - An application that fails this test is not valid, so it starts no
      benefit year. The model assumes the claimant can apply again once both
      parts are met and the earlier year is over. We found no rule that sets
      another wait. Then describe that later claim, with the same earlier
      year.

    Claims that continue past January 1, and later claims. For a continuing
    claim, enter a negative unemployment_insurance_benefit_year_start_day
    and a positive unemployment_insurance_benefits_already_paid. The model
    then charges no second waiting week and subtracts the amount already paid
    from the benefit year's maximum. In weeks_unemployed, count only weeks
    claimed in this calendar year within 52 weeks of the start. Do not add a
    waiting week. Without both entries as described, the model works out each
    calendar year separately with a new waiting week and a new maximum.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history as filed, do not add later work or pay, and do not mark the
      claim's own benefit year as an earlier one.
    - Enter oh_ui_base_period_wages again for the new year. Unlike the claim
      history, it grows with incomes when carried over, which can raise the
      benefit and change the result of the minimum average weekly wage test.
      oh_ui_qualifying_weeks keeps the last number entered.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and oh_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. If the claim
      described before it was valid, its benefit year is now the earlier one,
      even if it paid nothing. If that claim was not valid, keep the history
      from before it and add covered weeks and pay since. Enter every history
      input again, with false or zero for one that does not apply: each keeps
      the last value entered. Set the history inputs to false and zero only if
      no Ohio benefit year came before.

    Amounts fixed when a claim is filed. The law sets the minimum average
    weekly wage and the maximum weekly benefits by filing date (ORC
    4141.01(R)(3) and 4141.30(B)(3)). New amounts start on the Sunday of the
    week that includes January 1. The model uses the parameters in force on
    January 1 of the simulated year as a proxy for those on the filing date;
    within-year filing dates are not modeled. The six weeks and the three times
    do not change by year.
    - Claims filed December 28, 2025 to December 26, 2026, for weeks in 2027:
      the model wrongly refuses average weekly wages of $352 to $365. It also
      uses maximums of $648, $786 and $874 instead of $624, $757 and $842 for
      no, one or two, and three or more dependents. So the weekly benefit
      amount can be up to $24, $29 or $32 too high, from average weekly wages
      of $1,250, $1,516 or $1,686.
    - Claims filed December 29, 2024 to December 27, 2025, for weeks in 2026:
      the model wrongly refuses average weekly wages of $339 to $351. It uses
      the $624, $757 and $842 maximums instead of $600, $728 and $810. So the
      weekly benefit amount can be too high by up to the same amounts, from
      average weekly wages of $1,202, $1,458 or $1,622.
    - In a week with earnings the payment can be too high by more than that. A
      higher weekly benefit amount also raises the earnings that are
      disregarded, and it allows a payment for earnings that would otherwise
      be too high for any.
    - Describe a claim filed December 28 to 31, 2025 as a 2026 claim, and one
      filed December 27 to 31, 2026 as a 2027 claim.

    Not modeled: alternate and extended base periods, non-monetary eligibility
    (including separation, availability and work search), disqualifications,
    offsets (including pensions, severance and workers' compensation), Extended
    Benefits, training extensions, work sharing, interstate and combined-wage
    claims, claim processing and seasonal employment. Some seasonal claims have
    their own weeks and earnings (ORC 4141.33(C)); whether those replace the
    later-year test is not settled.

    Microsimulation limitation: the base-period wage, qualifying-week, weekly
    earnings and claim-history inputs default to 0 or false and are not imputed
    in national datasets, so the program is inert in dataset runs and produces
    nonzero benefits only when those inputs are supplied in the household
    calculator.
    """

    value_type = float
    entity = Person
    label = "Ohio unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "oh_ui_monetarily_eligible"
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-4141.01",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.29",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.30",
        # The test for a later benefit year
        "https://codes.ohio.gov/ohio-revised-code/section-4141.28",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.31",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.33",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.35",
        "https://dam.assets.ohio.gov/image/upload/jfs.ohio.gov/EBS/Programs%20Rules%20and%20Resources/OUIO/Valid_Applications.pdf#page=2",
        "https://www.supremecourt.ohio.gov/rod/docs/pdf/7/2007/2007-Ohio-4986.pdf#page=1",
        # First day of a benefit year, and backdating
        "https://dam.assets.ohio.gov/image/upload/jfs.ohio.gov/EBS/Programs%20Rules%20and%20Resources/OUIO/Filing_Applications_for_Benefits.pdf#page=1",
        "https://dam.assets.ohio.gov/image/upload/jfs.ohio.gov/EBS/Programs%20Rules%20and%20Resources/OUIO/Filing_Applications_for_Benefits.pdf#page=3",
        # Combined-wage claims, pay left out and federal service
        "https://www.law.cornell.edu/cfr/text/20/616.7",
        "https://www.law.cornell.edu/uscode/text/26/3306",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        # The 2025 minimum average weekly wage and maximums
        "https://www.lsc.ohio.gov/assets/legislation/136/hb96/en0/files/hb96-jfs-greenbook-as-enacted-136th-general-assembly.pdf#page=26",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.unemployment_insurance
        weekly_payable = person("oh_ui_weekly_payable", period)
        maximum_benefit = person("oh_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # A claim that began before January 1 and was paid then has served its one
        # waiting week (ORC 4141.29(B)) and used part of its one maximum (ORC
        # 4141.30(D)). Without both entries the year is worked out on its own.
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        already_paid = person("unemployment_insurance_benefits_already_paid", period)
        continuing = (start_day < 0) & (already_paid > 0)
        waiting_weeks = where(continuing, 0, p.duration.waiting_weeks)
        weeks_paid = max_(weeks_unemployed - waiting_weeks, 0)
        left = max_(maximum_benefit - where(continuing, already_paid, 0), 0)
        # ORC 4141.30(D) limits total benefits in dollars, not weeks.
        return min_(weekly_payable * weeks_paid, left)
