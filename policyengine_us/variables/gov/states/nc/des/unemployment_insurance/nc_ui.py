from policyengine_us.model_api import *


class nc_ui(Variable):
    documentation = """
    Regular North Carolina unemployment insurance for one claim. Weekly
    earnings are constant over the claimed weeks. Years before 2026 are not
    modeled and return zero.

    Later benefit years. "A valid claim for a second benefit year is one that
    meets the employment and wage standards in this subsection since the
    beginning date of the prior benefit year and before the date the new
    benefit claim is filed" (G.S. 96-14.1(b)). The standards are wages paid "in
    at least two quarters" and wages "totaling at least six times the average
    weekly insured wage". So a claimant with an earlier benefit year must meet
    both again, counting only wages paid between those dates. One who falls
    short gets no benefits, and nc_ui_weekly_benefit_amount is zero. Enter that
    history in unemployment_insurance_has_prior_benefit_year,
    unemployment_insurance_insured_wages_since_prior_benefit_year and
    nc_ui_quarters_with_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. A claimant with an earlier year
    whose wages or quarters are left at zero gets no benefits. Where the shared
    inputs' own notes differ from these, follow these for North Carolina.
    - Amount: about $7,888.31 for claims filed from January to July 2026 and
      $8,214.35 for claims filed from August 2026 to July 2027, set by
      nc_ui_claim_month. The model has no later wage yet, so it also uses
      $8,214.35 for claims filed from August 2027, though the law's figure
      will probably have changed. The statute does not say which calendar
      year's wage applies or when it changes. The model's choice is to change
      it each August 1, the computation date in G.S. 96-1(b)(7), to the wage
      of the calendar year before. We found no current figure from the
      Division of Employment Security, so the wage is an estimate from payroll
      data, and a claimant within a few dollars of the line can come out
      wrong.
    - Not used: unemployment_insurance_prior_weekly_benefit_amount and
      unemployment_insurance_wages_since_prior_benefit_year. No weekly benefit
      amount enters this test, so a later correction of one changes nothing
      here.
    - The base-period tests still apply. The two standards say "base period",
      and the text does not settle how that fits with the dates above. The
      model's choice is to require both: the standards met in the base period,
      and met again on all wages paid between those dates, including wages paid
      after the base period.
    - Which earlier year: the latest one set up under North Carolina's law
      before this claim, a combined-wage claim that North Carolina paid
      included (20 C.F.R. § 616.6(i)). The statute says only "the prior benefit
      year", so using the latest is the model's choice. Count it even if it
      paid nothing or its benefits were repaid, and do not look past it to an
      older year that paid: the statute does not mention payment.
    - Which not to mark: an application that set up no benefit year, including
      one refused under this test, because a benefit year needs "a valid claim"
      (G.S. 96-1(b)(5)). Leaving out a year under another state's law is the
      model's choice. Also not settled: an earlier claim that was withdrawn or
      later found not valid. The model follows what is marked.
    - Dates to count: from the first day of that year to the day before the
      new claim was filed. The year normally began on the Sunday of the week
      its claim was filed or, for a payroll-attached worker, the Sunday before
      the payroll week ended (G.S. 96-1(b)(5)). If the state backdated that
      earlier claim (04 NCAC 24B .0105), use the date it set. Where the new
      claim is the one backdated, whether to stop at the day it was filed or
      at the date the state set is not settled.
    - Go by when wages were paid, not when the work was done. The statute asks
      whether the claimant "has been paid wages". Count a paycheck for earlier
      work if it was paid between those dates, and leave out pay not yet paid
      when the new claim was filed, except back pay as described below. Pay
      counts as paid once the worker could draw it (04 NCAC 24A .0105(a)(48)).
      This replaces the wages input's own instruction to leave out pay for
      earlier work.
    - No work since: enter zero for both the wages and the quarters for a
      claimant who was paid in the earlier year and has done no paid work of any
      kind since it began, even if late pay for earlier work would meet the test.
      Enter the zeros even if you entered nothing for this year, because amounts
      entered for an earlier year carry over. That claimant then gets no benefits.
      If the claimant later does some paid work and files again, count all the
      insured wages since the earlier year again, the late pay too. The model does
      not check for the work itself. Federal law approves a state's law only if,
      among other things, "an individual who has received compensation during his
      benefit year is required to have had work since the beginning of such year
      in order to qualify for compensation in his next benefit year"
      (26 U.S.C. § 3304(a)(7)). The U.S. Department of Labor says that later
      pay for earlier work does not meet this, and that back pay, vacation pay,
      separation pay and disability pay are not work (Unemployment Insurance
      Program Letter 18-92). The letter is from 1992 and gives an expiration
      date of March 31, 1994, but the Department's page on this rule still
      cites it. The state's text asks only for wages paid, though its purpose
      is benefits "as required by federal law" (G.S. 96-14.1(a)). So refusing
      that claimant is the model's choice. So is taking any paid work as
      enough, insured or not, and then counting the insured late pay in full.
      Pay for work that isn't insured never counts toward the wages. A claimant
      whose earlier year paid nothing is not asked for work: enter the wages
      paid.
    - Quarters: count each calendar quarter in which such wages were paid. A
      quarter only partly between the dates counts if wages were paid in that
      part. The statute does not settle that, so it is the model's choice.
    - Wages to count: gross pay, "all remuneration for employment"
      (26 U.S.C. § 3306(b), which G.S. 96-1(b)(28) adopts), in jobs that North
      Carolina's unemployment insurance law covers. Include part-time work
      while drawing benefits, wages that are also in the new base period,
      bonuses, tips reported to the employer in writing (§ 3306(s)) and the
      worker's own 401(k) deferrals (§ 3306(r)(1)). Do not stop at the taxable
      wage limit.
    - A part-time job that never stopped: count its pay. The statute asks for
      wages paid, not for a break in work or a new job.
    - Back pay for a discharge: a state rule covers pay awarded and paid after
      the base period for loss of pay because of the discharge, under an order
      of a court, the National Labor Relations Board or another adjudicative
      agency, or by private agreement, consent or arbitration. It credits that
      pay to "the quarter in which the wages should have been paid" (04 NCAC
      24A .0105(a)(11)). The rule speaks of the base period. The model's choice
      is to use it for this test too: count such pay if it should have been
      paid between those dates, even if it was paid after the new claim was
      filed, and leave it out if it should have been paid before them.
    - Severance, unused leave paid out, and spreading a lump sum over several
      quarters: not settled. The model counts whatever is entered.
    - Work to leave out: self-employment, contractors included, and other work
      that G.S. 96-1(b)(12) and 26 U.S.C. § 3306(c) leave out, such as work for
      one's child or spouse, or under 21 for a parent; railroad work; a
      student's work for the school attended; work for a foreign government or
      an international organization; insurance sales paid only by commission;
      and farm or household work for an employer below the federal size tests.
      State and local government, tribal and nonprofit work counts, with the
      exceptions that G.S. 96-1(b)(12)b lists.
    - Payments that 26 U.S.C. § 3306(b) says are not wages. Under an employer's
      plan for its employees or a class of them: payments for medical or
      hospital costs of sickness or accident disability; for death; for
      sickness or accident disability, though those made to the worker or
      dependents are left out only if received under a workers' compensation
      law; and when a job ends because of death or retirement for disability,
      unless they would have been paid anyway. Also sickness, disability or
      medical payments made more than six calendar months after the last month
      worked for that employer; payments to or from the retirement and
      cafeteria plans that § 3306(b)(5) lists; the worker's Social Security tax
      or state unemployment payment, if the employer pays it without deducting
      it, for farm work or work in the employer's home; noncash pay for farm
      work or work outside the employer's trade or business; moving costs the
      worker could deduct; payments to a survivor or estate after the year of
      death; meals and lodging, scholarships, fringe benefits, and education,
      dependent care, health account and other benefits that the sections named
      in § 3306(b)(13), (14), (16) to (18) and (20) exclude from income; and
      the stock option and stock purchase plan amounts in § 3306(b)(19).
    - Work covered only by another state's law: not settled. A combined-wage
      claim transfers base-period wages only (20 C.F.R. § 616.8(a)). The
      model's choice is to count wages transferred to a North Carolina claim
      and leave out the rest.
    - Federal civilian and military work: leave it out on an ordinary claim
      (26 U.S.C. § 3306(c)(6)). On a claim based on federal service, count the
      service assigned to North Carolina. That is how the model reads
      5 U.S.C. § 8502(b). For military service that qualifies under
      5 U.S.C. § 8521(a)(1), enter the pay and allowances in the federal
      schedule that § 8521(a)(2) describes, not actual pay or basic pay alone.
      Use the pay grade at the latest discharge or release, and the schedule
      that applied when the first claim for the new benefit year was filed.
    - Apart from that back pay, wages paid after the new claim is filed do not
      count toward it, because the statute stops "before the date the new
      benefit claim is filed". The model assumes that a claimant who falls
      short can file again after being paid enough; then describe that later
      claim. We found no rule that sets a wait, and none that rules one out.
    - Alternative base period, the last four completed quarters: not modeled. A
      claimant whose regular base-period wages fall short is refused here even
      if those quarters would do. The statute says that this base period "may
      not be used by an individual in making a claim for benefits in the next
      benefit year" (G.S. 96-14.1(b)(2)); how far that reaches is not settled.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges a new waiting week, unless
    nc_ui_disaster_related_unemployment is true, and gives a new maximum
    benefit in each one, whatever the claim has already used.
    - The claim history and the quarter counts carry over: a later year without
      its own values keeps the last ones entered, wages in the same dollars.
      For a continuing claim, keep the history as filed, and do not mark the
      claim's own benefit year as an earlier one.
    - Enter nc_ui_base_period_wages and nc_ui_last_two_quarters_wages again for
      the new year. Unlike the claim history, they grow with incomes when
      carried over, which can change the weekly benefit amount and the
      base-period test.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and nc_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - If the claim was filed from August to December, enter 1 as the new year's
      nc_ui_claim_month. The average weekly insured wage then stays the one
      that applied at filing. The number of weeks reads January's unemployment
      rate, but every rate in the model gives 12 weeks.
    - If the claim was filed from January to July, the new year uses the wage
      from the August after filing, and no entry brings back the one that
      applied at filing. Where that wage is higher, some claimants are wrongly
      refused, under the base-period test or this one. For claims filed from
      January to July 2026, that is wages from about $7,888.31 to $8,214.34 in
      a 2027 run. For claims filed from January to July 2025, it is wages from
      about $7,530 to $7,888.30 in a 2026 run. The $7,530 is worked back from
      the 2025 maximum for workers' compensation, which G.S. 97-29(i) sets at
      1.1 times the same wage, to the nearest $2 (S.L. 2013-2, § 9(e)). A
      claim filed from January to July 2027 is still tested at $8,214.35 in a
      2028 run, because the model has no later wage yet.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. A claim refused under the base-period
      tests or this one set up none, so keep the history from before it and
      add insured wages paid since, with their quarters. If wages were entered
      as zero because the claimant had done no work (see "No work since"), put
      them back once there has been some. Enter every history input again, with
      false or zero for one that does not apply: each keeps the last value
      entered. Set the history inputs to false and zero only if no North
      Carolina benefit year came before. Enter nc_ui_claim_month and
      nc_ui_disaster_related_unemployment again too: each also keeps the last
      value entered.

    Not modeled: the alternative base period, non-monetary eligibility
    (including hours or days worked for payroll-attached claims),
    disqualifications, offsets (pensions, severance, workers' compensation),
    Extended Benefits, training extensions, work sharing, seasonal and
    corporate-owner limits, combined-wage claims, temporary supplements, tax
    withholding, or the timing of individual payments across calendar years.

    Microsimulation limitation: the wage, quarter and claim-history inputs
    default to zero or false and are not imputed in national datasets, so the
    program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "North Carolina Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.2.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.3.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-1.html",
        # When wages count as paid, back pay and backdated claims
        "http://reports.oah.state.nc.us/ncac/title%2004%20-%20commerce/chapter%2024%20-%20employment%20security/subchapter%20a/04%20ncac%2024a%20.0105.html",
        "http://reports.oah.state.nc.us/ncac/title%2004%20-%20commerce/chapter%2024%20-%20employment%20security/subchapter%20b/04%20ncac%2024b%20.0105.html",
        # Wages and covered work
        "https://www.law.cornell.edu/uscode/text/26/3304",
        "https://www.dol.gov/sites/dolgov/files/ETA/advisories/UIPL/1992/uipl_1892.html",
        "https://oui.doleta.gov/unemploy/pdf/uilaws_doubledip.pdf",
        "https://www.law.cornell.edu/uscode/text/26/3306",
        "https://www.law.cornell.edu/cfr/text/20/616.6",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        # Workers' compensation maximum, 1.1 times the average weekly insured wage
        "https://www.ncleg.gov/EnactedLegislation/SessionLaws/HTML/2013-2014/SL2013-2.html",
        "https://www.ic.nc.gov/workers-compensation-claims/maximum-weekly-compensation-rates",
    )
    defined_for = "nc_ui_monetarily_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.des.unemployment_insurance
        weekly_payable = person("nc_ui_weekly_payable", period)
        max_weeks = person("nc_ui_max_weeks", period)
        maximum_benefit = person("nc_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        disaster_related = person("nc_ui_disaster_related_unemployment", period)
        waiting_weeks = where(disaster_related, 0, p.waiting_weeks)
        # G.S. 96-14.3(a): weeks "allowed to receive unemployment benefits".
        weeks_paid = clip(weeks_unemployed - waiting_weeks, 0, max_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
