from policyengine_us.model_api import *


class nd_ui(Variable):
    documentation = """
    Annual North Dakota regular Unemployment Insurance benefit for one claim.
    North Dakota has no dependent allowance.

    Later benefit years. "[T]he wage credits of an individual earned during the
    period commencing with the end of the prior base period and ending on the
    date on which the individual filed a valid claim are not available for
    benefit purposes in a subsequent benefit year unless, in addition thereto,
    the individual has subsequently earned wages for insured work in an amount
    equal to at least ten times the individual's current weekly benefit amount"
    (N.D.C.C. § 52-06-04(2)). So a claimant with an earlier benefit year who
    earns ten times the amount keeps all the wages. One who falls short loses
    any earned from the day after the earlier base period ended to the day the
    earlier claim was filed, and the claim rests on the wages left.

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
    follow these for North Dakota. North Dakota does not use
    unemployment_insurance_prior_weekly_benefit_amount.

    What the model does with it:
    - A first claim, or a claimant who meets the test: the claim uses
      nd_ui_high_quarter_wages, nd_ui_second_high_quarter_wages,
      nd_ui_third_high_quarter_wages, nd_ui_base_period_wages and
      nd_ui_quarters_with_wages. The wages left are ignored.
    - A claimant who falls short: the weekly benefit amount, the two-quarter,
      1.5-times and $43 tests, the weeks and the maximum benefit all use the
      wages left, from the five inputs of the same names that end in
      "after_removal". The wages left are not put to the ten-times test again.
    - Example, with 2026 amounts: $15,000 and $7,500 in two quarters, earned
      between the end of the earlier base period and the earlier filing, and
      $3,000 since, in two quarters of $1,500. With all wages in, the weekly
      benefit amount is $357, and $3,000 is below 10 x $357 = $3,570. The
      $22,500 is lost. The $3,000 left gives $46 a week for up to 12 weeks.
    - A claimant who was paid in the earlier year and has no pay for work since
      it began: nothing is payable, whichever wages the claim rests on.
    - If a claimant falls short and the wages left are blank, the model takes
      it that none are left and pays nothing. If the law takes nothing away,
      enter the same five figures again. If you enter the same total and leave
      any of the others blank, the model takes those from the full record.
    - Enter the wages left even if the claim would fail the 1.5-times test with
      all wages in. Only the wages left have to meet it. A claimant who meets
      the ten-times test does not fall back on them, so that claimant can get
      less than one who falls just short. The law does not spell this out; it
      is how the model reads it.

    Wages left. Start with the wages in the five base-period inputs:
    - Take out pay for work done from the day after the earlier claim's base
      period ended to the day that claim was filed, that day included. Go by
      the dates of the work, not by payday. Split a pay period that crosses
      either date.
    - Keep pay for work done before or after those dates. Add nothing earned
      after the new base period.
    - Then rank the quarters again, and enter the three highest, the total and
      the number of quarters that still hold wages.
    - The earlier base period is counted back from the start of the earlier
      benefit year, which is the Sunday of the week that claim was filed
      (§ 52-01-01(3) and (6)).
    - Example: a claim filed Tuesday, February 4, 2025 has a year that began
      February 2 and a base period of October 2023 to September 2024. For the
      next claim, take out pay for work from October 1, 2024 to February 4,
      2025.
    - Near the start of a quarter the Sunday matters. A claim filed Thursday,
      January 2, 2025 has a year that began December 29, 2024, so its base
      period ended June 30, 2024. Take out pay for work from July 1, 2024 to
      January 2, 2025.
    - Late pay: "earned" does not settle how to treat pay for work done before
      the earlier base period ended that was paid in the new one. The model
      goes by when the work was done, so such pay stays in the wages left. It
      is not work since the earlier year, so a claimant who was paid in that
      year also needs pay for work done since it began. Pay at irregular
      intervals, such as a late commission, may belong in the quarters worked
      instead; nd_ui_base_period_wages explains.
    - Very large amounts: the model stores the full record in single precision,
      which does not hold every cent above $131,072. So when its total is above
      that, a claimant with all the wages in, within a few cents of 1.5 times
      the highest quarter, can land on either side of it: within a cent or two
      just above $131,072, and about 20 cents at $2 million. The wages left keep
      every cent. nd_ui_monetarily_eligible lists the entries that the model refuses.
    - Severance, vacation pay and bonuses: the law does not say when they are
      earned. The model's choice is to treat severance as earned on the day the
      job ended, and the others when the work that they reward was done.
    - Back pay: the law does not settle when it is earned for this test. The
      model's choice is to count it in the weeks it covers. § 52-01-01(31)
      gives a rule for quarters only to decide insured status, and only for
      back pay awarded under a state or federal statute.

    Which earlier year, and which weekly benefit amount:
    - The earlier year is the latest one set up under North Dakota law before
      this claim, a combined-wage claim that North Dakota paid included. Count
      it even if it paid nothing or its benefits were later repaid, because the
      law asks about a valid claim, not about payment.
    - A valid claim is one filed by "an individual who has registered for work"
      and whose wages are enough under § 52-06-04 (N.D. Admin. Code
      § 27-03-01-01(11)). nd_ui_monetarily_eligible looks at the wages. The
      model does not ask about registration, so check that yourself. Mark an
      earlier claim if the claimant had registered for work and
      nd_ui_monetarily_eligible is true for it, even if nd_ui is zero. Do not
      mark one if the claimant never registered or the wages were too low.
    - If only the wages left are too low, the law does not settle whether a
      year starts. The model's choice is that none does, because the state sets
      the first day of a benefit year only for a claimant who "has been paid
      the wages required under section 52-06-04" (§ 52-06-09).
    - Do not mark a claim refused only for lack of work since a paid year,
      unless the state did start a benefit year on it. This too is the model's
      choice.
    - A year under another state's law, and a claim that was cancelled: not
      settled. Leaving them out is the model's choice.
    - A benefit year lasts 52 weeks, or 53 if the next base period would
      otherwise overlap its own. No new one can start before it ends
      (§ 52-01-01(6)).
    - The test uses the new claim's weekly benefit amount with all wages in,
      after the minimum and maximum and before the deduction for earnings. For
      a claimant who falls short, the payment uses the amount without the lost
      wages. The law does not say whether "current" means the amount before or
      after the wages are taken out. This is the model's choice. After removal,
      the test in the example above would be only 10 x $46 = $460.
    - If the state corrects the wages behind the amount, enter the corrected
      ones in all the base-period inputs. The law does not say whether that
      reopens the test.

    Wages since the earlier claim, for the ten-times test:
    - Days to count: work from the day after the earlier claim was filed to the
      day the new one is filed. Leave out work between the Sunday that began
      the earlier benefit year and the filing day, that day included. The law
      gives no last day. Stopping at the new filing is the model's choice.
    - The model assumes that a claimant whose wages miss the tests can file
      again after earning enough; then describe that later claim. We found no
      rule that sets a wait. The model does not give the lost wages back if
      more is earned later in a benefit year that has started.
    - Wages to count: gross pay for work done on those days in insured work,
      even if not yet paid. Insured work is employment for employers that the
      state's law covers. Include part-time work while drawing benefits, wages
      that are also in the new base period, commissions, bonuses, noncash pay
      and tips.
    - A job that never stopped counts too. The law asks for wages earned since
      the filing, not for a return to work.
    - The state's glossary counts from "the separation from employment within
      the first claim" instead. The model follows the statute, which counts
      from the filing.
    - Leave out severance from a job that ended by the day the earlier claim
      was filed, which is the model's choice. Counting back pay if the weeks it
      covers are after that filing is the model's choice too. If back pay is
      the only pay since an earlier year that paid benefits, see the next part.
    - Wages to leave out: pay for work up to the day the earlier claim was
      filed, even if it was paid later; self-employment income; and work that
      § 52-01-01(17) and (18) leave out of employment on the terms they set,
      such as work for a church, as an elected official, for one's son,
      daughter or spouse, by a minor for a parent in the parent's household, or
      by students for their school, and some farm and domestic work.
    - Payments that § 52-01-01(31) says are not wages, on the terms it sets.
      Under an employer's plan: for sickness or accident disability, though
      those made to the worker or dependents are left out only if received
      under a workforce safety and insurance law; for medical or hospital
      costs; and for death. Also sickness, disability or medical payments made
      more than six calendar months after the last month worked; payments from
      or to the retirement plans and annuities it lists, though pay a worker
      elects to put in a 401(k) counts; the worker's Social Security tax, if
      the employer pays it without deducting it; noncash pay for work outside
      the employer's trade or business; meals and lodging that the worker can
      leave out of income under 26 U.S.C. § 119; and payments under a
      supplemental unemployment plan that meets its eight conditions. Its
      exception for dismissal pay covers only payments before December 31,
      1951, so the model counts severance as wages.
    - Work in another state: leave out work covered only by that state's law.
      On a combined-wage claim, wages transferred to North Dakota are treated
      as insured (§ 52-02-15(3)), so count those earned since the earlier
      filing. Whether later pay from such work counts is not settled, and the
      model counts whatever is entered.
    - Federal civilian and military work: leave it out on an ordinary claim
      (§ 52-01-01(18)). On a claim based on federal service, count the service
      assigned to North Dakota. That is how the model reads 5 U.S.C. §§ 8502(b)
      and 8521(b). For military service, enter the pay and allowances in the
      federal schedule that § 8521(a)(2) describes, not actual pay or basic pay
      alone. Use the pay grade at the latest discharge or release, and the
      schedule that applied when the first claim for the new benefit year was
      filed.

    Work since an earlier year that paid benefits:
    - Who is asked: only a claimant marked in
      unemployment_insurance_received_in_prior_benefit_year. The amount asked
      for is a cent or more.
    - Why: federal law approves a state's law only if, among other things, "an
      individual who has received compensation during his benefit year is
      required to have had work since the beginning of such year in order to
      qualify for compensation in his next benefit year" (26 U.S.C.
      § 3304(a)(7)). That tells the state what its law must ask; it does not
      itself refuse a claimant. The U.S. Department of Labor says that the
      claimant "must perform services for remuneration after the beginning of
      the first benefit year" (Unemployment Insurance Program Letter 18-92,
      from 1992, which the Department's page on this rule still cites). We
      found no North Dakota section that asks for it. § 52-07.1-03(3)(c), on
      extended benefits, only describes such a law. So asking for the work is
      the model's choice.
    - How much, and what kind: federal law leaves this to state law. North
      Dakota sets it only in the ten-times test, which decides whether the
      earlier wages are lost. A claimant who falls short of that test can still
      be paid on the wages left, and there the model asks only for some paid
      work of any kind. That too is the model's choice.
    - What to enter: put pay for all work done from the Sunday that began the
      earlier benefit year to the day the new claim is filed in
      unemployment_insurance_wages_since_prior_benefit_year. Include insured
      work, work up to the day the earlier claim was filed, work that is not
      insured and genuine self-employment. Leave out volunteer work. The model
      reads the larger of this and the insured wages, so it can stay at zero if
      insured wages are entered.
    - What is not work: the Department says that pay received since the year
      began for work done before it does not count, and neither do back pay,
      vacation pay, separation pay and disability pay. Leave them out of this
      input. If a claimant who was paid in the earlier year has only such pay
      since, enter zero in both inputs for pay since that year. For the
      ten-times test that is the model's choice. The model then pays nothing,
      as it should without work. But it shows that test as missed, and the
      weekly benefit amount for the wages left, even if such pay would have met
      the test. A claimant who has some pay for work too can enter both inputs
      as these notes say.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges a new waiting week and gives a
    new maximum benefit in each one, whatever the claim has already used.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history inputs as they were for the old year, and do not mark the
      claim's own benefit year as an earlier one.
    - Enter all ten wage inputs again for the new year:
      nd_ui_high_quarter_wages, nd_ui_second_high_quarter_wages,
      nd_ui_third_high_quarter_wages, nd_ui_base_period_wages and
      nd_ui_quarters_with_wages, and the five of the same names that end in
      "after_removal". Unlike the claim history, the eight in dollars grow with
      incomes when carried over. Growth can raise the weekly benefit amount and
      with it the ten-times test, so a claimant who met the test can then fall
      short. The 1.5-times test reads grown wages to the nearest cent, so a
      total of exactly 1.5 times the highest quarter can come out just short,
      and nothing is then payable. If only some are entered again, the wages
      left can grow past the full ones, and the model then pays a claimant who
      falls short nothing.
    - Enter the day the benefit year began as a negative number, as explained
      under the maximum weekly benefit amount.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and nd_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them, the wages left included.
    - For a different claim, enter that claim's own history. If the claim
      described before it was a valid claim, as above, its year is now the
      earlier one, even if it paid nothing. If not, keep the history from before
      it and add the insured wages, and the pay for any work, earned since.
      Work out and enter all ten wage inputs again, because the new claim has a
      new base period. Enter every history input again, with false or zero for
      one that does not apply: each keeps the last value entered. Set the
      history inputs to false and zero only if no North Dakota benefit year
      came before.

    Maximum weekly benefit amount. It changes on the first Sunday of July:
    $786 from July 7, 2024, $815 from July 6, 2025 and $800 from July 5, 2026.
    We read § 52-06-04(1) to give a claim the maximum in force when its benefit
    year begins, for the whole year. What a week pays and the ten-times test
    both use it. So enter the day that the benefit year began in
    unemployment_insurance_benefit_year_start_day:
    - It is the Sunday of the week the claim was filed in. A claim filed July 1
      to 4, 2026 has a year that began June 28, so it keeps $815.
    - If the benefit year began in the year modeled, count January 1 as day 1.
      July 5, 2026 is day 186.
    - If it began the year before, count back from January 1 and enter a
      negative number. For 2026, June 29, 2025 is -186. For 2027, July 5, 2026
      is -180.
    - The day does not carry over. Enter it again for each year.
    - If no day is entered, the model uses the maximum of January 1. For a
      claimant at a maximum that can be wrong, both in what a week pays and in
      the test. Take a benefit year that began July 5, 2026, run for 2026
      without its day: the model uses $815, not $800, and pay since the earlier
      claim of $8,000.00 to $8,149.99 wrongly fails.
    - The model holds no maximum from before July 7, 2024. A benefit year that
      began earlier gets $786.

    Not modeled: non-monetary eligibility; disqualifications; the pension
    offset (N.D.C.C. § 52-06-02(15)); the ownership-interest wage caps
    (§ 52-06-04(2)), which are a different ten times and which
    nd_ui_base_period_wages describes; how combined-wage claims are put
    together; Extended Benefits; and a federally reimbursed suspension of the
    waiting week.

    The benefit year is treated as the calendar year, so the maximum benefit
    amount caps calendar-year benefits.

    Microsimulation limitation: the wage, quarter, weekly-earnings and
    claim-history inputs default to 0 or false and are not imputed, so this
    program is inert in dataset runs unless those direct inputs are supplied. A
    dataset can impute weeks_unemployed, but weeks without wages pay nothing.
    """

    value_type = float
    entity = Person
    label = "North Dakota Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "nd_ui_monetarily_eligible"
    reference = (
        # N.D.C.C. chapter 52-06: PDF pages 1 and 8 to 11
        "https://ndlegis.gov/cencode/t52c06.pdf#page=1",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=8",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=9",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=10",
        # § 52-01-01: base period and benefit year, employment, wages
        "https://ndlegis.gov/cencode/t52c01.pdf#page=1",
        "https://ndlegis.gov/cencode/t52c01.pdf#page=5",
        "https://ndlegis.gov/cencode/t52c01.pdf#page=8",
        "https://ndlegis.gov/cencode/t52c01.pdf#page=12",
        # §§ 52-02-15 and 52-07.1-03, then N.D. Admin. Code § 27-03-01-01
        "https://ndlegis.gov/cencode/t52c02.pdf#page=4",
        "https://ndlegis.gov/api/cencode/t52c07-1.pdf#page=1",
        "https://ndlegis.gov/api/acdata/pdf/27-03-01.pdf#page=2",
        "https://www.jobsnd.com/sites/default/files/documents/jsnd-documents/UI/uiclaimantguidejsnd4003_0824%202026%20(3).pdf#page=25",
        "https://www.jobsnd.com/unemployment-individuals/glossary-unemployment-insurance-terms",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/uscode/text/26/3304",
        # U.S. Department of Labor: Unemployment Insurance Program Letter 18-92, then
        # its page on work between two benefit years
        "https://www.dol.gov/sites/dolgov/files/ETA/advisories/UIPL/1992/uipl_1892.html",
        "https://oui.doleta.gov/unemploy/pdf/uilaws_doubledip.pdf",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.jsnd.unemployment_insurance
        weeks_paid = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        annual = person("nd_ui_weekly_payable", period) * weeks_paid
        return min_(annual, person("nd_ui_maximum_benefit_amount", period))
