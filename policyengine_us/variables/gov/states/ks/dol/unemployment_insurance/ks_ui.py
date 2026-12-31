from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._benefit_year import (
    READ_THE_START_DAY,
    leaves_paid_weeks_open,
    remaining_benefit,
    weekly_earnings,
    shows_time_before_this_year,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    with_start_days,
)


class ks_ui(Variable):
    documentation = """
    Annual Kansas regular Unemployment Insurance benefit for one claim. Kansas
    has no dependent allowance.

    Later benefit years. "[T]he wage credits of an individual earned during the
    period commencing with the end of a prior base period and ending on the
    date that such individual filed a valid initial claim shall not be
    available for benefit purposes in a subsequent benefit year unless, in
    addition thereto, such individual has returned to work and subsequently
    earned wages for insured work in an amount equal to at least eight times
    the claimant's current weekly benefit amount" (K.S.A. 44-705(e)). So a
    claimant with an earlier benefit year who earns eight times the amount
    keeps all the wages. One who falls short loses any wages earned in that
    period, and the claim rests on the wages left.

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
    follow these for Kansas. Kansas does not use
    unemployment_insurance_prior_weekly_benefit_amount.

    What the model does with it:
    - A first claim, or a claimant who meets the test: the claim uses
      ks_ui_high_quarter_wages, ks_ui_base_period_wages and
      ks_ui_quarters_with_wages. The wages left are ignored.
    - A claimant who falls short: the weekly benefit amount, the 30-times and
      two-quarter tests and the maximum benefit use the wages left, from
      ks_ui_high_quarter_wages_after_removal,
      ks_ui_base_period_wages_after_removal and
      ks_ui_quarters_with_wages_after_removal. ks_ui_weekly_benefit_amount then
      shows the amount those wages give, which is never below the minimum, even
      when nothing is payable. The wages left are not put to the eight-times
      test again.
    - Example, with 2026 amounts: $15,000 earned between the end of the earlier
      base period and the earlier filing, and $5,000 since, in two quarters of
      $2,500. With all wages in, the weekly benefit amount is $637, and $5,000
      is below 8 x $637 = $5,096. The $15,000 is lost. The $5,000 left gives
      the $159 minimum and meets 30 x $159 = $4,770, so the claim pays $159 a
      week, up to $5,000 / 3 = $1,666.
    - A claimant who was paid in the earlier year and has no pay for work since
      it began: nothing is payable, whichever wages the claim rests on.
    - If a claimant falls short and the total left is blank, the model takes it
      that no wages are left and pays nothing. If the law takes nothing away,
      enter the full total again as the total left. The other two figures can
      then stay blank, in every year of the claim.
    - If wages were lost, the number of quarters left can stay blank if the total
      and the highest quarter left are entered. The highest quarter left can stay
      blank if it gives the maximum weekly benefit amount even after losing all
      that was lost. With both blank, the total left must also be more than the full
      record's highest quarter: otherwise only one quarter may be left, and the
      model refuses the claim. To be safe, enter all three.
    - Enter the wages left even if the claim would fail the 30-times test with
      all wages in. Only the wages left have to meet it. A claimant who meets
      the eight-times test does not fall back on them, so that claimant can get
      less than one who falls just short. The law does not spell this out; it
      is how the model reads it.

    Wages left. Start with the wages in the three base-period inputs:
    - Take out pay for work done from the day after the earlier claim's base
      period ended to the day that claim was filed, that day included. Go by
      when the work was done, not by payday. Split a pay period that crosses
      either date.
    - Keep pay for work done before or after those dates. Add nothing earned
      after the new base period.
    - Severance that ks_ui_base_period_wages says to include: the law does not
      say when it is earned. The model's choice is to treat it as earned on the
      day the job ended, so take it out if the job ended in that time.
    - Then enter the highest quarter, the total and the number of quarters that
      still hold wages. The highest quarter may be a different one.
    - The earlier base period is counted back from the start of the earlier
      benefit year, which is the Sunday of the week that claim was filed
      (44-703(b) and (d)). A claim filed January 2, 2025 has a year that began
      December 29, 2024, so its base period ended June 30, 2024.
    - Example: a claim filed February 3, 2025 has a base period that ended
      September 30, 2024. For the next claim, take out pay for work from
      October 1, 2024 to February 3, 2025.
    - Late pay: the law's words leave in place pay for work done before the
      earlier base period ended, even if it was paid in the new one. The model
      takes "earned" to mean when the work was done, so such pay stays in the
      wages left, even a commission that is settled later. That is the model's
      choice, and we found no Kansas text on how the state treats such pay. It
      is not work since the earlier year, so a claimant who was paid in that
      year also needs pay for work done since it began. A claimant whose
      earlier year paid nothing does not.
    - The quarter for late pay: pay still owed 21 days after its pay period
      counts as paid on the 21st day (44-703(o)). So pay for a period that
      ended on August 31, received in October, counts as paid on September 21.
      For a commission with a yearly pay period, the 21 days run from the end
      of that year.
    - Lowering the weekly benefit amount and the maximum benefit too is how the
      model reads "shall not be available for benefit purposes". The law does
      not say it outright. 44-704(h) uses "for benefit purposes" when it says
      which wages count toward both.

    Which earlier year, and which weekly benefit amount:
    - The earlier year is the latest one set up under Kansas law before this
      claim, a combined-wage claim that Kansas paid included (20 C.F.R.
      § 616.8(a)). Count it even if it paid nothing or its benefits were later
      repaid, because the law asks about a valid claim, not about payment.
    - Do not mark an application that was not a valid claim. 44-703(d) treats a
      claim as valid if its wages meet 44-705(e). The model reads that to mean
      that no other claim is valid. So a claim sets up a benefit year if
      ks_ui_monetarily_eligible is true, even if ks_ui is zero, and none starts
      if its wages miss the 30-times or two-quarter test.
    - A claimant refused only because no work was done since a paid year may
      still have a valid claim under 44-703(d), and so a new benefit year. The
      law does not settle this, or whether work after the filing would open the
      claim. The model pays nothing, and counts work only to the day of filing.
      For a later claim, do not mark the refused one as an earlier year: keep
      the history from before it, and add the pay earned since. If the state
      did start a benefit year on the refused claim, mark that year instead,
      and mark it as paid only if it paid benefits. Both are the model's
      choice.
    - A year under another state's law is not settled for Kansas's eight-times
      test. Federal law does not require the work described below in that case,
      and leaves it to state law. Leaving such a year out of both is the
      model's choice.
    - An exception for separation pay: a claimant "whose benefit amount is
      completely reduced" for 52 or more weeks by separation, termination,
      severance or similar pay gets a new benefit year once that pay is used
      up, "[n]otwithstanding the reemployment provisions of K.S.A. 44-705(e)"
      (44-704(i)(3)). It rests on the earlier claim's base period. Set the
      history inputs to false and zero and enter that base period's wages.
    - The test uses the new claim's weekly benefit amount with all wages in,
      after the minimum and maximum and before the deduction for earnings. For
      a claimant who falls short, the payment uses the amount without the lost
      wages. The law does not say outright that the two differ, or whether
      "current" means the amount before or after the wages are taken out. This
      is the model's choice. Taking them out first would lower the test, to as
      little as 8 x $159 = $1,272 in 2026, and more claimants would pass.
    - If the state corrects the wages behind the amount, enter the corrected
      ones in all the base-period inputs. The law does not say whether that
      reopens the test, so using the corrected amount is the model's choice.

    Wages since the earlier claim, for the eight-times test:
    - Days to count: work from the day after the earlier claim was filed to the
      day the new one is filed. Leave out work between the Sunday that began
      the earlier benefit year and the filing day, that day included. The law
      gives no last day. Stopping at the new filing is the model's choice,
      because the claim must be valid when it is filed.
    - The model assumes that a claimant whose wages miss the tests can file
      again after earning enough; then describe that later claim. We found no
      rule that sets a wait. A claim payable on the wages left starts a benefit
      year. The model does not give the lost wages back if more is earned later
      in it.
    - Wages to count: gross pay for work done on those days in insured work,
      which is "employment for employers" (44-703(r)), even if not yet paid,
      because the test asks what was earned. Include part-time work while
      drawing benefits, wages that are also in the new base period,
      commissions, bonuses, noncash pay and tips reported in writing to the
      employer (44-703(o)).
    - Back pay from an award or a settlement: it belongs to the weeks that the
      award or agreement names. If that names none, it belongs to the weeks
      when, "in the judgment of the secretary," it would have been paid
      (44-703(o)). Count it if those weeks are after the earlier filing. If it
      is the only pay since an earlier year that paid benefits, see the next
      part.
    - Pay above the yearly taxable wage limit: count it. This is the model's
      choice. 44-703(o)(1) and (2) leave that pay out of "wages", the word in
      this test and in the maximum benefit (44-704(g)). 44-703(a)(3) puts it
      back into "total wages", the words in the 30-times test and the weekly
      benefit amount, but it names only (o)(1), the limit through 2025, and not
      (o)(2), the limit from 2026.
    - A job that never stopped: count its pay for those days. The law does not
      settle whether keeping a job is having "returned to work", so that is the
      model's choice. The law takes away only wages earned up to the earlier
      filing, so later pay from that job stays available either way.
    - Severance, and bonuses that first come due after a job ends: leave them
      out for a job lost before the earlier claim, which the model reads as not
      earned after a return to work. For a later job it is not settled.
      44-704(f)(2)(C) says that most such pay is not wages, but only "[f]or the
      purposes of this section", and this test is in another one, 44-705. The
      model counts whatever is entered. ks_ui_base_period_wages covers such pay
      in the base period.
    - Wages to leave out: pay for work up to the day the earlier claim was
      filed, even if it was paid later; self-employment income; and work that
      44-703(i)(4) leaves out of employment, such as work for a church, for
      one's son, daughter or spouse, or under 21 for a parent, work by students
      for their school, and insurance sales paid only by commission.
    - Payments that 44-703(o) says are not wages, on the terms it sets. Under
      an employer's plan: for sickness or accident disability, though those
      made to the worker or dependents are left out only if made under a
      workers' compensation law; for medical or hospital costs; for death; and
      when a job ends because of death or retirement for disability, unless
      they would have been paid anyway. Also sickness, disability or medical
      payments made more than six calendar months after the last month worked;
      payments from or to the retirement plans, annuities and cafeteria plans
      it lists, though pay a worker elects to put in a 401(k) counts; the
      worker's Social Security tax, if the employer pays it without deducting
      it, for farm work or work in the employer's home; noncash pay for farm
      work or for work outside the employer's trade or business; deductible
      moving costs; payments to a survivor or estate after the year of death;
      health savings account contributions; and dependent care, meals and
      lodging, scholarships, awards, education help and fringe benefits that 26
      U.S.C. §§ 74(c), 117, 119, 127, 129 and 132 leave out of income.
    - Work in another state: leave out work covered only by that state's law.
      On a combined-wage claim, base-period wages transferred to Kansas are
      treated as insured (44-714(j)(4)), so count those earned since the
      earlier filing. Whether later pay from such work counts is not settled,
      and the model counts whatever is entered.
    - Federal civilian and military work: leave it out on an ordinary claim
      (44-703(i)(4)). On a claim based on federal service, count the service
      assigned to Kansas. That is how the model reads 5 U.S.C. §§ 8502(b) and
      8521(b). For military service, enter the pay and allowances in the
      federal schedule that § 8521(a)(2) describes, not actual pay or basic pay
      alone. Use the pay grade at the latest discharge or release, and the
      schedule that applied when the first claim for the new benefit year was
      filed.

    Work since an earlier year that paid benefits:
    - Who is asked: only a claimant marked in
      unemployment_insurance_received_in_prior_benefit_year. One whose earlier
      year paid nothing is not asked, and neither is a first claim. The amount
      asked for is a cent or more.
    - Why: federal law approves a state's law only if, among other things, "an
      individual who has received compensation during his benefit year is
      required to have had work since the beginning of such year in order to
      qualify for compensation in his next benefit year" (26 U.S.C.
      § 3304(a)(7)). That tells the state what its law must ask; it does not
      itself refuse a claimant. The U.S. Department of Labor says that the
      claimant "must perform services for remuneration after the beginning of
      the first benefit year" (Unemployment Insurance Program Letter 18-92). The
      letter is from 1992 and gives an expiration date of March 31, 1994, but
      the Department's page on this rule still cites it. No section of the
      Kansas Employment Security Law states the rule, and none says that the
      whole act must be read to conform to federal law. We could not open the
      claimant handbook. So asking for the work is the model's choice.
    - How much, and what kind: federal law leaves the amount of work, and
      whether it must be insured, to state law. Kansas sets them only in the
      eight-times test, which decides whether the earlier wages are lost. A
      claimant who falls short of that test can still be paid on the wages
      left, and there the model asks only for some paid work of any kind. That
      too is the model's choice.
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
      since, enter zero in both wage inputs. That also keeps back pay out of
      the eight-times test for that claimant. Kansas's words, "has returned to
      work and subsequently earned", support it, but it is the model's reading.

    Claims that continue past January 1, and later claims. The maximum benefit
    (44-704(g)), the maximum weeks (44-704(j)) and the one waiting week
    (44-705(d)(1)) are for a whole benefit year. A new claim filed from April 5
    through December 26, 2020 needed no waiting week (44-705(d)(2)(A)(ii)).
    Enter its start day, because a blank one keeps the week.
    For a claim that began the year
    before, enter unemployment_insurance_benefit_year_start_day as a negative
    number. The next part explains. The model then counts what the claim used
    before January 1:
    - Benefits and weeks: the model takes off what the claim was paid before
      January 1. That is the amount in ks_ui_benefits_already_paid_reported or,
      if none is entered, its own Kansas benefit for the year before, when that
      year is entered too and describes the same claim. Enter that year's start
      day as well, and its weeks_unemployed. With a blank day, nothing shows which
      claim that year describes, whatever else is entered for it. With zero weeks,
      it describes no claim either, because the zero can be a blank. A benefit
      entered in ks_ui for that year counts without weeks if the year has no weekly
      earnings or this year's ks_ui_weeks_already_paid_reported gives a
      consistent count. Enter that count with the actual prior dollars to
      settle partial weeks even without last year's weeks out of work. Leave an
      unpaid waiting week out. Dollars and weeks reduce separate limits.
    - If some of those weeks had earnings, enter last year's
      ks_ui_gross_weekly_earnings too. Left blank, every week counts as paid in full.
      Then the model takes off too much money if it works out last year's benefit
      itself, and too few weeks if only the amount paid is entered.
    - The waiting week counts as served by January 1 only if something shows it:
      a payment before then, or last year's inputs with a week out of work in
      which the claimant was eligible. If nothing does, the model takes the week
      this year. Count it in weeks_unemployed if ks_ui_waiting_weeks is 1, and
      enter last year's weeks_unemployed if it was served then.
    - With neither the amount paid nor last year's start day and weeks, the model
      can't tell whether the week was served or what is left of the maximum. The
      claim then gets what a blank start day would give it, but no more than its own
      amounts pay for all its weeks. The same goes for an entered payment of zero,
      but then it gets no less than its own amounts pay after a waiting week. So if
      the claimant had no week out of work last year, enter zero as the amount
      already paid.
    - Without a valid paid count, an amount above zero can also leave the number of paid weeks open: last year
      has weekly earnings, but its start day is blank. The claim then gets what a
      blank start day would give it too, but no more than is left after the fewest
      weeks that can have paid the amount. Last year's start day and weeks out of
      work, entered together, settle it.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history inputs as they were for the old year, and do not mark the
      claim's own benefit year as an earlier one. If an earlier benefit year, or
      the insured wages since it, are entered only for the new year, the model
      reads the new year's history and wages left for the old year too, because
      it is one claim.
    - Enter all six wage inputs again for the new year:
      ks_ui_high_quarter_wages, ks_ui_base_period_wages,
      ks_ui_quarters_with_wages, ks_ui_high_quarter_wages_after_removal,
      ks_ui_base_period_wages_after_removal and
      ks_ui_quarters_with_wages_after_removal. Unlike the claim history, the
      four in dollars grow with incomes when carried over. Growth can raise the
      weekly benefit amount and with it the eight-times test. A claimant who
      met the test can then fall short, and is paid only on the wages left, or
      nothing if those are blank. If only some are entered again, the wages
      left can grow past the full ones, and the model then refuses the claim.
      Each amount that grows is also rounded to a cent on its own, so a total
      of equal quarters can come out a cent above their sum. The model allows
      for that. ks_ui_second_high_quarter_wages grows too, but no formula reads
      it.
    - Enter unemployment_insurance_benefit_year_start_day again too, as a
      negative number. It does not carry over. Left blank, it makes a continuing
      claim one that begins in the new year, with a new waiting week and a new
      maximum benefit.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and ks_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
      If earnings stopped, enter zero or set ks_ui_earnings_stopped for
      this year. This year's own earnings entry wins.
    - Entering zero in last year's ks_ui means nothing was paid, as does
      entering zero in ks_ui_benefits_already_paid_reported this year.
      Without either entry, the model works out last year's payment from
      that year's weeks and wages for the same claim.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them, the wages left included.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. If it did not, keep the history from before
      it and add the insured wages, and the pay for any work, earned since.
      Work out and enter all six wage inputs again, because the new claim has a
      new base period. The wages to take out still depend on the earlier claim
      that set up a benefit year. Enter every history input again, with false
      or zero for one that does not apply: each keeps the last value entered.
      Set the history inputs to false and zero only if no Kansas benefit year
      came before, or for the separation-pay exception above.

    Minimum and maximum weekly benefit amounts. Each July 1 the law changes
    both. It fixes them for a claim when its benefit year begins (44-704(c),
    (d) and (e)), so new amounts apply to benefit years that begin on or after
    July 1. In 2026 the first of those began on Sunday, July 5. The model reads
    both on the day in unemployment_insurance_benefit_year_start_day:
    - For a benefit year that begins in the year being modeled, enter its first
      day, a Sunday, as a day of the year: 186 for July 5, 2026. That claim
      gets $165 and $663, not $159 and $637.
    - For a claim that continues from the year before, enter the number of days
      from that Sunday to January 1, as a negative number. For a benefit year
      that began May 31, 2026, enter -215 for 2027. That claim keeps $159 and
      $637, if the amount paid or last year's inputs are entered too, as the part
      above says. The model goes back 366 days at most.
    - Left blank, the day is January 1. Then claims filed from July 5, 2026 are
      run for 2026 on $159 and $637, and claims filed earlier in 2026 are run
      for 2027 on $165 and $663. A weekly benefit amount between the two limits
      in both years does not depend on them. With a weekly benefit amount at a
      limit in both years, the first group wrongly meets a test, and the second
      wrongly misses it, in the ranges in the next two points.
    - The eight-times test: $5,096.00 to $5,303.99 of wages since the earlier
      claim at the maximum, or $1,272.00 to $1,319.99 at the minimum. The
      claimant then keeps, or loses, the earlier wages by mistake.
    - The 30-times test, on whichever wages the claim rests on: $19,110.00 to
      $19,889.99 at the maximum, or $4,770.00 to $4,949.99 at the minimum. For
      example, a claimant who falls short and has $2,400 left in each of two
      quarters, $4,800 in all, meets 30 x $159 = $4,770 but not 30 x $165 =
      $4,950. If the claim is filed from July 5, 2026, the law pays nothing,
      but with the day blank the model pays it in 2026. If it was filed earlier
      in 2026, with the day blank the model wrongly refuses it in 2027.
    - A weekly benefit amount that is at the limit in only one of the two years
      has narrower ranges. The same happens around every other July 1.
    - A claim filed July 1 to 4, 2026 has a benefit year that began on Sunday,
      June 28, which is day 179. Its base period is January to December 2025,
      not April 2025 to March 2026. Its minimum is $159, from the maximum
      "effective as of the beginning" of that year (44-704(d)). Its maximum is
      not settled.
      44-704(c) applies the new $663 "only to those claims filed in that
      period", which starts July 1. But 44-704(c) and (e) both pay the maximum
      "in effect when the benefit year to which the claim relates was first
      established", which points to $637. The state's notice in the Kansas
      Register gives $165 and $663 to new claims filed on or after July 1. The
      model uses the benefit year's $159 and $637.
    - ks_ui_max_weeks uses the same start for both the week and dollar limits.
      Covered claims from January 1, 2020 through September 4, 2021 get 26
      weeks in those pay years. Annual data cannot split payments at the
      September cutoff. Blank starts and 2022 payments keep the ordinary limit.

    Not modeled: alternative base periods, including a claim after a qualifying
    injury (44-705(g)), which has no eight-times test of its own; waiting-week
    waivers for specified closures; payment for the waiting week itself on claims
    before April 1, 2021, after three more weeks out of work in a row
    (44-705(d)(3)), unless the dollars and weeks entered as paid include it;
    non-monetary eligibility;
    disqualifications; pension, severance, separation-pay and workers'
    compensation offsets; Extended Benefits and training extensions; and shared
    work.

    Microsimulation limitation: wage, quarter, weekly-earnings,
    weeks-unemployed and claim-history inputs default to 0 or false and are not
    imputed, so this program is inert in dataset runs unless calculator users
    supply those inputs.
    """

    value_type = float
    entity = Person
    label = "Kansas Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ks_ui_monetarily_eligible"
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
        # Kansas Register, Doc. No. 054254: amounts for claims from July 1, 2026
        "https://rules.ks.gov/api/policy-library-public/collections/29b1a920-facc-44b1-89b2-a5ef675bf1bc/policies/0df07f6b-2266-46bd-8990-972d1140fe24/document/67035ebc-7a09-4b84-8803-3654beabce65",
        # K.S.A. 44-703 and 44-714
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0003.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0014.html",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/uscode/text/26/3304",
        # U.S. Department of Labor: Unemployment Insurance Program Letter 18-92, then
        # its page on work between two benefit years
        "https://www.dol.gov/sites/dolgov/files/ETA/advisories/UIPL/1992/uipl_1892.html",
        "https://oui.doleta.gov/unemploy/pdf/uilaws_doubledip.pdf",
    )

    def formula(person, period, parameters):
        weeks_unemployed = person("weeks_unemployed", period)
        waiting_weeks = person("ks_ui_waiting_weeks", period)
        weeks = max_(weeks_unemployed - waiting_weeks, 0)
        # § 44-704(j) expressly limits the count of benefit weeks, and § 44-704(g)
        # limits the total. Both are for the whole benefit year, so what the claim
        # was paid before this year comes off them.
        max_weeks = person("ks_ui_max_weeks", period)
        weeks_already_paid = person("ks_ui_weeks_already_paid", period)
        already_paid = person("ks_ui_benefits_already_paid", period)
        mba = person("ks_ui_maximum_benefit_amount", period)
        payable = person("ks_ui_weekly_payable", period)
        benefit = remaining_benefit(
            weeks, max_weeks, weeks_already_paid, already_paid, mba, payable
        )

        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        is_unknown = start_day < 0
        if np.any(is_unknown):
            weeks_are_open = leaves_paid_weeks_open(person, period)
            is_shown = shows_time_before_this_year(person, period, parameters)
            is_unknown = is_unknown & (weeks_are_open | ~is_shown)
        if not np.any(is_unknown):
            return benefit
        # Nothing shows whether these claims served the waiting week or were paid
        # before this year, or how many weeks an entered amount paid. They get what a
        # blank start day gives, held between the least and the most that their own
        # amounts can give.
        blank = with_start_days(
            person,
            period,
            parameters,
            READ_THE_START_DAY,
            np.zeros_like(start_day),
            {
                "ks_ui_gross_weekly_earnings": weekly_earnings(
                    person, period, parameters
                )
            },
        )
        # A blank start day also takes off a waiting week.
        p = parameters(period).gov.states.ks.dol.unemployment_insurance
        weeks_after_waiting = max_(weeks_unemployed - p.waiting_weeks, 0)
        blank_weeks = where(weeks_are_open, weeks_after_waiting, weeks)
        blank_benefit = min_(
            min_(blank_weeks, max_weeks) * blank["ks_ui_weekly_payable"],
            blank["ks_ui_maximum_benefit_amount"],
        )
        # An entered amount comes off with the fewest weeks that can have paid it. No
        # week pays more than the weekly benefit amount, so the claim has used at least
        # those weeks, and the law never gives more than what is left after them.
        most = where(
            weeks_are_open,
            benefit,
            min_(min_(weeks_unemployed, max_weeks) * payable, mba),
        )
        # With zero entered as paid, only the waiting week is unknown.
        is_entered = person("ks_ui_benefits_already_paid_reported", period) >= 0
        least = where(is_entered & ~weeks_are_open, benefit, 0)
        return where(is_unknown, min_(max_(blank_benefit, least), most), benefit)
