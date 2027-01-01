from policyengine_us.model_api import *


class sd_ui(Variable):
    documentation = """
    Annual South Dakota regular unemployment insurance benefit for one claim.
    The state calls the program Reemployment Assistance. It has no dependent
    allowance.

    Later benefit years. "The wage credits of an individual earned in
    employment with base period employers during the period commencing with the
    end of the base period and ending on the date on which the individual filed
    a valid claim are not available for benefit purposes in a subsequent
    benefit year unless, in addition thereto, the individual has earned wages
    in insured employment, since the establishment of the individual's previous
    benefit year, in an amount equivalent to at least four times the
    individual's current weekly benefit amount" (SDCL § 61-6-36). So a claimant
    with an earlier benefit year who earns four times the amount keeps all the
    wages. One who falls short loses any that the section takes away, and the
    claim rests on the wages left. The section adds: "It is the purpose of this section to prevent any
    individual from receiving benefits in more than one benefit year as the
    result of one separation from work."

    A second rule covers a claimant whose earlier year paid benefits. The model
    asks for pay from some work since that year began, because federal law
    requires the state's law to ask for it. "Work since an earlier year that
    paid benefits", below, explains.

    Enter the history in unemployment_insurance_has_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year. If the
    earlier year paid benefits for any week, also set
    unemployment_insurance_received_in_prior_benefit_year to true. Without it
    the model does not ask for work since. Set it to true even if the benefits
    were later repaid, which is the model's choice. For a year that paid, also
    enter pay for all work since it began, insured or not, in
    unemployment_insurance_wages_since_prior_benefit_year. The defaults
    describe a first claim. Where those inputs' own notes differ from these,
    follow these for South Dakota. South Dakota does not use
    unemployment_insurance_prior_weekly_benefit_amount.

    What the model does with it:
    - A first claim, or a claimant who meets the test: the claim uses
      sd_ui_high_quarter_wages and sd_ui_base_period_wages. The wages left are
      ignored.
    - A claimant who falls short: the weekly benefit amount, the $728 and
      20-times tests and the maximum benefit use the wages left, from
      sd_ui_high_quarter_wages_after_removal and
      sd_ui_base_period_wages_after_removal. The wages left are not put to the
      four-times test again.
    - Example, with 2026 amounts: one employer, who also paid the claimant in
      the earlier base period, paid $10,400 in October to December 2024 and
      $9,600 from January 1 to March 24, 2025, when the earlier claim was
      filed. The claimant has earned $1,400 since: $780 in April to June and
      $620 in July to September 2025. With all wages in, the weekly benefit
      amount is $400, and $1,400 is below 4 x $400 = $1,600. The $20,000 is
      lost. The $780 gives $30 a week, and $620 is at least 20 x $30 = $600, so
      the claim pays $30 a week, up to $1,400 / 3 = $466.
    - A claimant who was paid in the earlier year and has no pay for work since
      it began: nothing is payable, whichever wages the claim rests on.
    - If a claimant falls short and the wages left are blank, the model takes
      it that none are left and pays nothing. If the law takes nothing away,
      enter the same two figures again. If you enter the same total and leave
      the other blank, the model takes it from the full record.
    - Enter the wages left even if the claim would fail the 20-times test with
      all wages in. Only the wages left have to meet it. A claimant who meets
      the four-times test does not fall back on them, so that claimant can get
      less than one who falls just short. The law does not spell this out; it
      is how the model reads it.
    - Falling short can lose wages without ending the claim, because the
      section says that the wages "are not available". Another section, on
      extended benefits, speaks of a claimant "precluded from receiving regular
      benefits by reason of the provision in § 61-6-36" (§ 61-6-58(1)). The
      model reads that as one whose wages left don't qualify. We found no state
      page that explains the rule.

    Wages left. Start with the wages in the two base-period inputs:
    - Take out pay for work done from the day after the earlier claim's base
      period ended to the day that claim was filed, that day included, if the
      employer also paid the claimant in the earlier claim's base period. Go by
      when the work was done, not by payday. Split a pay period that crosses
      either date.
    - Keep pay from any other employer, even from the job whose loss led to the
      earlier claim. This is not settled. The section says "base period
      employers" and not which claim's. The model reads the earlier claim's,
      for two reasons. "[T]he base period" in the same sentence is the earlier
      one. And if the new claim's were meant, the words would leave nobody out:
      any employer whose pay from that time is in the new base period is one of
      its employers. But the model's reading fits the section's stated purpose
      less well, and we found no decision on it. On the other reading, take out
      the pay from every employer. Whether a business that changed hands is the
      same employer is not settled either.
    - Keep pay for work done before or after those dates. Add nothing earned
      after the new base period.
    - Late pay: the section's words leave in place pay for work done before the
      earlier base period ended, even if it was paid in the new one. The model
      takes "earned" to mean when the work was done, so such pay stays in the
      wages left. That is the model's choice. It is not work since the earlier
      year, so a claimant who was paid in that year also needs pay for work
      done since it began.
    - Severance that sd_ui_base_period_wages says to include: the law does not
      say when it is earned. The model's choice is to treat it as earned on the
      day the job ended.
    - Back pay, and vacation pay paid out when a job ends: we found no South
      Dakota rule on when they are earned. The model uses whatever is entered.
      Settle on one day for such a payment, and use it both here and in the
      wages since the earlier claim.
    - Then enter the highest quarter and the total that are left. The highest
      quarter may be a different one.
    - Example: a claim filed Monday, March 24, 2025 has a benefit year that
      began on Sunday, March 23, and a base period of October 2023 to September
      2024. For the next claim, take out pay for work from October 1, 2024 to
      March 24, 2025.
    - Count each base period back from the Sunday on which that claim took
      effect, normally the Sunday of the week in which it was filed (ARSD
      47:06:04:11.01). The state's page counts it from the claim's effective
      date. A claim filed Thursday, January 2, 2025 took effect on December 29,
      2024, so its base period is July 2023 to June 2024. For the next claim,
      take out pay for work from July 1, 2024 to January 2, 2025. § 61-1-1(3)
      begins the year on the filing day instead, which would give October 2023
      to September 2024. Following the state's page is the model's choice.
    - If the wages left don't qualify, the base period may change to the four
      latest completed quarters. § 61-1-1(2) does that for a claimant who
      misses the wage tests "due to insufficient wages", and does not say
      whether losing wages under § 61-6-36 counts. The model does not choose a
      base period. Enter both sets of figures for the same one.
    - Lowering the weekly benefit amount and the maximum benefit too is how the
      model reads "not available for benefit purposes".

    Which earlier year, and which weekly benefit amount:
    - The earlier year is the latest South Dakota one before this claim, a
      combined-wage claim that South Dakota paid included
      (20 C.F.R. § 616.8(a)). Count it even if it paid nothing. The section
      asks for a "previous benefit year", not for payment, though its purpose
      sentence leaves some doubt.
    - Do not mark a claim that was found ineligible, or that was withdrawn
      within the 15 days for an appeal (ARSD 47:06:04:16; SDCL § 61-7-5).
      Neither starts a benefit year. Nor does one "filed sufficiently in
      advance of anticipated unemployment to make the limitations of this
      section ineffective", which § 61-6-36 calls invalid.
    - Whether a claim starts a benefit year if it is refused only because of
      § 61-6-36, or for lack of work since a paid year, is not settled. For a
      later claim, do not mark the refused one as an earlier year: keep the
      history from before it, and add the pay earned since. If the state did
      start a benefit year on it, mark that year instead, and mark it as paid
      only if it paid benefits. Both are the model's choice.
    - A year under another state's law: leave it out, which is the model's
      choice. § 61-1-1(3) and (4) define a benefit year by a claim for benefits
      "as provided in this title".
    - The test uses the new claim's weekly benefit amount with all wages in,
      after the maximum and before the deduction for earnings. For a claimant
      who falls short, the payment uses the amount without the lost wages. The
      law does not settle whether "current" means the amount before or after
      the wages are taken out. This is the model's choice. Taking them out
      first would lower the test, to 4 x $30 = $120 in the example above, and
      that claimant would pass.
    - If the state corrects the wages behind the amount, enter the corrected
      ones in all the base-period inputs. The law does not say whether that
      reopens the test, so using the corrected amount is the model's choice.

    Wages since the earlier claim, for the four-times test:
    - Days to count: work from the day after the earlier claim was filed to the
      day the new one is filed. Neither end is settled. The section counts
      wages "since the establishment" of the earlier year. A benefit year
      begins on the day the claim is filed (§ 61-1-1(3)), but a state rule
      makes the claim effective on the Sunday of that week
      (ARSD 47:06:04:11.01). The section gives no last day.
    - The model assumes that a claimant whose wages miss the tests can file
      again after earning enough; then describe that later claim. We found no
      rule that sets a wait. The model does not give the lost wages back if
      more is earned later in a benefit year that has started.
    - Wages to count: gross pay for work done on those days in insured work,
      which is "employment for employers" (§ 61-1-1(15)), even if not yet paid,
      which is the model's choice. Include part-time work while drawing
      benefits, a job that never stopped (the law does not ask for a return to
      work), wages that are also in the new base period, commissions, bonuses,
      noncash pay, and tips that the federal unemployment tax covers
      (§ 61-1-1(17)).
    - Pay above $15,000 a year from one employer: count it. § 61-1-46(10)
      leaves that pay out of "wages", "[a]s used in this title". But the
      state's page says that the weekly amount is "1/26th of the wages paid in
      the highest quarter" and names no limit. Counting it here and in the base
      period is the model's choice.
    - Back pay, and vacation pay paid out when a job ends: we found no South
      Dakota rule on when they are earned. The model counts whatever is
      entered. If they are the only pay since an earlier year that paid
      benefits, see the next part.
    - Severance: the law counts it only if the employer was legally required to
      pay it (§ 61-1-50). Leave it out for a job that ended on or before the
      day the earlier claim was filed.
    - Pay to leave out: pay for work up to the day the earlier claim was filed,
      even if it was paid later; self-employment income; and work that sections
      61-1-31 to 61-1-44 leave out of employment, on the terms they set. That
      includes work that the Federal Unemployment Tax Act exempts, such as work
      for a church, though §§ 61-1-13 and 61-1-15 bring in other government and
      nonprofit work; work for a foreign government; for one's son, daughter or
      spouse, or under 21 for a parent; insurance sales paid only by
      commission; newspaper delivery under 18; and some work by students,
      student nurses, interns and hospital patients. Farm and household work
      counts only for an employer above the sizes in §§ 61-1-17 and 61-1-19.
    - Mixed work for one employer: if half or more of a pay period's work is
      covered, all of it is; if more than half is not, none is (§ 61-1-45,
      which does not apply where any of it is under a federal unemployment
      system).
    - Payments that are not wages: weekend training pay from the South Dakota
      National Guard (§ 61-1-47); payments under an employer's general plan for
      medical costs, death or a qualified retirement plan, though a worker's
      own elective contributions count; payments under such a plan for sickness
      or accident disability, though those made to the worker or a dependent
      are left out only if made under a workers' compensation law (§ 61-1-48);
      and the worker's Social Security tax, if the employer pays it without
      deducting it (§ 61-1-49).
    - Work in another state: on an ordinary claim, leave out work covered only
      by that state's law. On a combined-wage claim, count the base-period
      wages transferred to South Dakota that were earned since the earlier
      claim was filed. That is how the model reads 20 C.F.R. § 616.8(a), which
      has the state that pays decide the claim on its own wages and those
      transferred to it. Whether such work after the base period counts is not
      settled, and the model counts whatever is entered.
    - Federal civilian and military work: leave it out on an ordinary claim
      (§ 61-1-32). On a claim based on it, count it, and treat the federal
      employer like any other. That is the model's choice. For military
      service, enter the pay and allowances in the federal schedule that
      5 U.S.C. § 8521(a)(2) describes, not actual pay or basic pay alone. Use
      the pay grade at the latest discharge or release, and the schedule that
      applied when the first claim for the new benefit year was filed.

    Work since an earlier year that paid benefits:
    - Who is asked: only a claimant marked in
      unemployment_insurance_received_in_prior_benefit_year. One whose earlier
      year paid nothing is not asked, and neither is a first claim. The amount
      asked for is a cent or more.
    - Why: federal law approves a state's law only if, among other things, "an
      individual who has received compensation during his benefit year is
      required to have had work since the beginning of such year in order to
      qualify for compensation in his next benefit year"
      (26 U.S.C. § 3304(a)(7)). That tells the state what its law must ask; it
      does not itself refuse a claimant. The U.S. Department of Labor says that
      the claimant "must perform services for remuneration after the beginning
      of the first benefit year" (Unemployment Insurance Program Letter 18-92).
      The letter is from 1992 and gives an expiration date of March 31, 1994,
      but the Department's page on this rule still cites it. South Dakota's law
      says that § 61-6-36 meets that requirement (§ 61-6-58(1)), and the
      section's stated purpose is to prevent benefits in a second year from one
      separation. But its words only take wages away, and only from some
      employers. A claimant whose other wages qualify would be paid with no
      work since. So asking for the work is the model's choice.
    - How much, and what kind: federal law leaves that to state law, and South
      Dakota sets it only in the four-times test. For a claimant who can be
      paid on the wages left, the model asks only for some paid work of any
      kind. That too is the model's choice.
    - What to enter: put pay for all work done from the Sunday that began the
      earlier benefit year to the day the new claim is filed in
      unemployment_insurance_wages_since_prior_benefit_year. Include insured
      work, work up to the day the earlier claim was filed, work that is not
      insured and genuine self-employment. Leave out volunteer work. The model
      reads the larger of this and the insured wages, so it can stay at zero if
      insured wages are entered.
    - What is not work: the Department says that pay received since the year
      began for work done before it does not count, and neither do back pay,
      vacation pay, separation pay and disability pay. If a claimant who was
      paid in the earlier year has only such pay since, enter zero in both wage
      inputs. The model then pays nothing, which is its choice. But it also
      leaves that pay out of the four-times test and can show the weekly
      benefit amount for the wages left, even if severance that the law counts
      would have met the test. A claimant who has some pay for work too can
      enter both inputs as these notes say.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own, but a claim has one waiting week and one maximum
    benefit.
    - For a claim that began last year, enter its start day, as explained under
      the maximum weekly benefit amount, and what it was paid before January 1 in
      unemployment_insurance_benefits_already_paid. The model takes that off the
      maximum benefit, and charges no second waiting week if it is above zero.
    - If no amount is entered, the model uses its own benefit for last year, if
      that year has the claim's start day and weeks_unemployed. A week out of work
      for which the claim could be paid then also shows that the waiting week was
      served. Enter an earlier benefit year, and the pay since, for both years. The
      model counts pay for the four-times test up to the day the claim was filed,
      so a claim has one result. If the two years give different ones, whichever
      is wrong, the model doesn't use last year's benefit or weeks.
    - Someone who lived in another state last year needs the amount entered: the
      model works out South Dakota benefits only for a year with South Dakota as
      the state.
    - If neither is entered, the model charges a waiting week and gives the whole
      maximum benefit, which can be too little or too much. Zero as the amount
      paid doesn't show whether the waiting week was served. Then the model
      charges one, unless last year's weeks show it.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history inputs as they were for the old year, and do not mark the
      claim's own benefit year as an earlier one.
    - Enter the day the benefit year began as a negative number, as explained
      under the maximum weekly benefit amount. The model then keeps last year's
      amounts of the four wage inputs that have no entry for the new year:
      sd_ui_high_quarter_wages, sd_ui_base_period_wages,
      sd_ui_high_quarter_wages_after_removal and
      sd_ui_base_period_wages_after_removal. Entering the same amounts again
      gives the same result. With several people, either enter an input again for
      all of them or for none.
    - Without that day, they grow with incomes, as for a new claim. Growth can
      raise the weekly benefit amount and with it the four-times test. A
      claimant who met the test can then fall short, and is paid only on the
      wages left, or nothing if those are blank.
      sd_ui_second_high_quarter_wages always grows, but no formula reads it.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and sd_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them, the wages left included.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. If it did not, keep the history from before
      it and add the pay earned since. Work out and enter all four wage inputs
      again, because the new claim has a new base period. Enter every history
      input again, with false or zero for one that does not apply: each keeps
      the last value entered. Set the history inputs to false and zero only if
      no South Dakota benefit year came before.

    Maximum weekly benefit amount. The law sets one for each fiscal year from
    July 1 (§ 61-6-2) and fixes a claim's amount for its whole benefit year
    (§ 61-1-1(19)). It is $553 from July 6, 2025 and $575 from July 5, 2026.
    What a week pays, the four-times and 20-times tests and the 26-times limit
    all use it. So enter the day that the benefit year began in
    unemployment_insurance_benefit_year_start_day:
    - It is the Sunday on which the claim took effect.
    - If the benefit year began in the year modeled, count January 1 as day 1.
      July 5, 2026 is day 186.
    - If it began the year before, count back from January 1 and enter a
      negative number. For 2027, March 22, 2026 is -285 and July 5, 2026 is
      -180.
    - The day does not carry over. Enter it again for each year.
    - If no day is entered, the model uses the maximum of January 1. For a
      claimant with a highest quarter of $14,404 or more that can be wrong, in
      what a week pays and in both tests. Take a benefit year that began July
      5, 2026, run for 2026 without its day: the model uses up to $553, not
      $575. With a highest quarter of $14,950 or more, wages since the earlier
      claim of $2,212.00 to $2,299.99 then wrongly meet the four-times test.
    - A claim filed July 1 to 4, 2026 takes effect on Sunday, June 28, which
      gives $553. Whether that is right is not settled: the law says "[f]or
      each fiscal year", and the state's page says "[e]ffective July 5, 2026".
      Two kinds of claim take effect on another day (ARSD 47:06:04:11.01). With
      good cause it can be an earlier one. A transitional claim, filed without
      a break as the earlier year ends, takes effect on the Sunday after that
      year. If the earlier year began July 6, 2025, that is July 5, 2026: $575.
    - The model holds no maximum from before July 6, 2025. A benefit year that
      began earlier gets $553.

    Not modeled: alternate and disability-extended base periods; non-monetary
    eligibility; disqualifications; pension, severance, vacation, holiday,
    workers' compensation, and other offsets; concurrent-employer wage
    exclusions; limits on when seasonal wages can be used; the agency's
    nonstatutory 40-hour partial-benefit test; Extended Benefits; trade and
    training extensions; and work sharing.

    Microsimulation limitation: wage, weekly-earnings and claim-history inputs
    default to zero or false and are not imputed, so this program is inert in
    dataset runs unless those inputs are supplied. A dataset can impute
    weeks_unemployed, but weeks without wages pay nothing.
    """

    value_type = float
    entity = Person
    label = "South Dakota Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "sd_ui_monetarily_eligible"
    reference = (
        "https://sdlegislature.gov/api/Statutes/61-6-1.html",
        "https://sdlegislature.gov/api/Statutes/61-6-2.html",
        "https://sdlegislature.gov/api/Statutes/61-6-8.html",
        "https://sdlegislature.gov/api/Statutes/61-6-36.html",
        "https://sdlegislature.gov/api/Statutes/61-6-58.html",
        "https://sdlegislature.gov/api/Statutes/61-7-5.html",
        # SDCL chapter 61-1, definitions
        "https://sdlegislature.gov/api/Statutes/61-1.html?all=true",
        "https://sdlegislature.gov/api/Rules/47:06:04:11.01.html",
        "https://sdlegislature.gov/api/Rules/47:06:04:16.html",
        # South Dakota Department of Labor and Regulation
        "https://dlr.sd.gov/ra/individuals/wage_requirements.aspx",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/uscode/text/26/3304",
        # U.S. Department of Labor: Unemployment Insurance Program Letter 18-92, then
        # its page on work between two benefit years
        "https://www.dol.gov/sites/dolgov/files/ETA/advisories/UIPL/1992/uipl_1892.html",
        "https://oui.doleta.gov/unemploy/pdf/uilaws_doubledip.pdf",
    )

    def formula(person, period, parameters):
        weekly_payable = person("sd_ui_weekly_payable", period)
        # The maximum is a total for the claim, so what it was paid before this year
        # comes off it.
        maximum_benefit_amount = person("sd_ui_maximum_benefit_amount", period)
        already_paid = person("sd_ui_benefits_already_paid", period)
        left_to_pay = max_(maximum_benefit_amount - already_paid, 0)
        weeks_unemployed = person("weeks_unemployed", period)
        waiting_weeks = person("sd_ui_waiting_weeks", period)
        weeks_paid = max_(weeks_unemployed - waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, left_to_pay)
