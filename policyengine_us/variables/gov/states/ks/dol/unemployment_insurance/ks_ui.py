from policyengine_us.model_api import *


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
    the claimant's current weekly benefit amount" (K.S.A. 44-705(e)). Enter
    that history in unemployment_insurance_has_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. A claimant with an earlier year
    whose wages since are left at zero gets no benefits. Where those inputs'
    own notes differ from these, follow these for Kansas. Kansas uses neither
    unemployment_insurance_prior_weekly_benefit_amount nor
    unemployment_insurance_wages_since_prior_benefit_year.
    - Failing this test does not change ks_ui_weekly_benefit_amount or
      ks_ui_maximum_benefit_amount, only what is paid.
    - A claimant who falls short: the law takes away the wages earned from the
      end of the earlier base period to the day the earlier claim was filed.
      The model refuses the whole claim. That is stricter than the law where
      the wages left over still meet both base-period tests. If all of those
      were earned after the earlier claim was filed, this takes $4,770.00 to
      $5,095.99 of them, in at least two quarters, and a weekly benefit amount
      of at least $597 with the earlier wages in. The model then pays nothing
      where the law would still pay up to $1,698 for the claim. Those figures
      use the limits on the weekly benefit amount that the model reads for
      2026. With those it reads for 2027 they are $4,950.00 to $5,303.99, at
      least $619 and up to $1,767.
    - Late pay: the law's words leave in place pay for work done before the
      earlier base period ended, even if it was paid in the new one, such as
      September pay received in October. The model reads them that way. A
      claimant with such pay can lose benefits outside those ranges, and more
      than those amounts.
    - To take away only the wages the law takes away, run the claim again for a
      claimant who falls short. Leave those wages out of
      ks_ui_high_quarter_wages, ks_ui_base_period_wages and
      ks_ui_quarters_with_wages, and set the history inputs to false and zero,
      because the law does not put the wages left over to this test. Do not do
      this for a claimant who passes, who keeps all the wages.
    - The second run gives what the law pays, as the model reads it, only if
      the rest of the model fits the claim. Check three things. First, the
      limits: a claim filed from July 1, 2026 has a $165 minimum, but the model
      uses $159 for 2026. So $4,800 left over passes at 30 x $159 = $4,770 and
      is paid, where the law asks for 30 x $165 = $4,950 and pays nothing.
      Second, what the claim has already used: a claim that began before
      January 1 has only its remaining dollars and weeks left, but the model
      gives a full new maximum. Third, the waiting week: the model charges one
      in every calendar year.
    - Which earlier year: the latest one set up under Kansas law before this
      claim, a combined-wage claim that Kansas paid included
      (20 C.F.R. § 616.8(a)). Count it even if it paid nothing or its benefits
      were later repaid, because the law asks about a valid claim, not about
      payment.
    - Which not to mark: an application that was not a valid claim. A claim is
      valid only if its wages meet 44-705(e) (44-703(d)), so the model reads
      the law to say that a claim refused for falling short, with nothing left
      to pay, sets up no benefit year. A year under another state's law is not
      settled; leaving it out is the model's choice.
    - An exception for separation pay: a claimant "whose benefit amount is
      completely reduced" for 52 or more weeks by separation, termination,
      severance or similar pay gets a new benefit year once that pay is used
      up, "[n]otwithstanding the reemployment provisions of K.S.A. 44-705(e)"
      (44-704(i)(3)). It rests on the earlier claim's base period. Set the
      history inputs to false and zero and enter that base period's wages.
    - Weekly benefit amount: the new claim's, after the minimum and maximum and
      before the deduction for earnings. The law does not settle whether
      "current" means the amount with the earlier wages in or taken out.
      Leaving them in is the model's choice. Taking them out would lower the
      test, to as little as 8 x $159 = $1,272 in 2026, and more claimants would
      pass. If the state corrects the wages behind the amount, enter the
      corrected ones in all the base-period inputs. The law does not say
      whether that reopens the test, so using the corrected amount is the
      model's choice.
    - Days to count: work from the day after the earlier claim was filed to the
      day the new one is filed. A Kansas benefit year begins on the Sunday of
      the week its claim is filed (44-703(d)); leave out work between that
      Sunday and the filing day, that day included. The law gives no last day.
      Stopping at the new filing is the model's choice, because the claim must
      be valid when it is filed. A claimant who falls short can file again
      after earning enough; then describe that later claim. We found no rule
      that sets a wait.
    - Wages to count: gross pay for work done on those days in insured work,
      which is "employment for employers" (44-703(r)), even if not yet paid,
      because the test asks what was earned. Include part-time work while
      drawing benefits, wages that are also in the new base period,
      commissions, bonuses, noncash pay and tips reported in writing to the
      employer (44-703(o)).
    - Back pay from an award or a settlement: it belongs to the weeks that the
      award or agreement names. If that names none, it belongs to the weeks
      when, "in the judgment of the secretary," it would have been paid
      (44-703(o)). Count it if those weeks are after the earlier filing.
    - Pay above the yearly taxable wage limit: count it. This is the model's
      choice. 44-703(o)(1) and (2) leave that pay out of "wages", the word in
      this test. 44-703(a)(3) puts it back into "total wages", the words in the
      30-times test and the weekly benefit amount.
    - A job that never stopped: count its pay for those days. The law does not
      settle whether keeping a job is having "returned to work", so that is the
      model's choice. The law takes away only wages earned up to the earlier
      filing, so later pay from that job stays available either way.
    - Severance: leave out severance from a job lost before the earlier claim,
      which the model reads as not earned after a return to work. For a later
      job it is not settled. 44-704(f)(2) says that most severance is not
      wages, but only "[f]or the purposes of this section", and this test is in
      another one, 44-705. The model counts whatever is entered.
      ks_ui_base_period_wages covers severance paid in the base period.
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
      lodging, scholarships, awards, education help and fringe benefits that
      26 U.S.C. §§ 74(c), 117, 119, 127, 129 and 132 leave out of income.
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

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges a new waiting week and gives a
    new maximum benefit in each one, whatever the claim has already used.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history inputs as they were for the old year, and do not mark the
      claim's own benefit year as an earlier one.
    - Enter ks_ui_high_quarter_wages and ks_ui_base_period_wages again for the
      new year. Unlike the claim history, they grow with incomes when carried
      over. That can raise the weekly benefit amount and with it this test, so
      a claimant who passed can fail. ks_ui_second_high_quarter_wages grows
      too, but no formula reads it.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and ks_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. If it was refused for falling short, with
      nothing left to pay, keep the history from before it and add insured
      wages earned since. Enter every history input again, with false or zero
      for one that does not apply: each keeps the last value entered. Set the
      history inputs to false and zero only if no Kansas benefit year came
      before, or where a note above says to: to run a claim again after it
      falls short, or for the separation-pay exception.

    Minimum and maximum weekly benefit amounts. Each July 1 the law changes
    both. It fixes them for a claim when its benefit year begins (44-704(c) and
    (d)). The model uses the January 1 amounts all year, and Kansas does not
    read unemployment_insurance_benefit_year_start_day. So claims filed from
    July 1, 2026 are run for 2026 on $159 and $637, not $165 and $663, and
    claims filed earlier in 2026 are run for 2027 on $165 and $663, not $159
    and $637. A weekly benefit amount between the two limits in both years does
    not depend on them. With a weekly benefit amount at a limit in both years,
    the first group wrongly passes, and the second wrongly fails, in these
    ranges:
    - This test: $5,096.00 to $5,303.99 of wages since the earlier claim at the
      maximum, or $1,272.00 to $1,319.99 at the minimum.
    - The 30-times test: $19,110.00 to $19,889.99 of base-period wages at the
      maximum, or $4,770.00 to $4,949.99 at the minimum.
    - A weekly benefit amount that is at the limit in only one of the two years
      has narrower ranges. The same happens around every other July 1.
    - A claim filed July 1 to 4, 2026 has a benefit year that began on Sunday,
      June 28. Its minimum is the one in effect that day, $159 (44-704(d)). The
      law does not settle which maximum it gets: 44-704(c) goes by the period
      in which a claim is filed and by when its benefit year was established.
    The unemployment rate that sets the maximum weeks is also fixed when the
    benefit year begins, but every rate in the model gives 16 weeks.

    Not modeled: alternative base periods, including a claim after a qualifying
    injury (44-705(g)), which has no eight-times test of its own; waiting-week
    waivers for specified closures; non-monetary eligibility;
    disqualifications; pension, severance, separation-pay and workers'
    compensation offsets; Extended Benefits and training extensions; shared
    work; and benefit-year timing, meaning amounts fixed when a benefit year
    begins and weeks or benefits already used before January 1.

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
        # K.S.A. 44-703 and 44-714
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0003.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0014.html",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance
        weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        # § 44-704(j) expressly limits the count of benefit weeks.
        weeks_paid = min_(weeks, person("ks_ui_max_weeks", period))
        payable = person("ks_ui_weekly_payable", period)
        mba = person("ks_ui_maximum_benefit_amount", period)
        return min_(weeks_paid * payable, mba)
