from policyengine_us.model_api import *


class mo_ui(Variable):
    documentation = """
    Annual Missouri regular Unemployment Insurance benefit for one claim.

    The first claimed week is the waiting week. It becomes compensable once
    the remaining claim balance is at most that week's payment
    (RSMo § 288.040.1(4)), so the annual amount pays it only when the claimed
    weeks reach the maximum benefit amount.

    Later benefit years. "The wage credits of an individual earned during the
    period commencing with the end of a prior base period and ending on the
    date on which he or she filed an allowed initial claim shall not be
    available for benefit purposes in a subsequent benefit year unless, in
    addition thereto, such individual has subsequently earned either wages for
    insured work in an amount equal to at least five times his or her current
    weekly benefit amount or wages in an amount equal to at least ten times his
    or her current weekly benefit amount" (§ 288.060.4). A claimant who falls
    short gets no benefits, though failing this test does not change
    mo_ui_weekly_benefit_amount or mo_ui_maximum_benefit_amount. Enter that
    history in unemployment_insurance_has_prior_benefit_year,
    unemployment_insurance_insured_wages_since_prior_benefit_year and
    unemployment_insurance_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. A claimant with an earlier year
    whose pay is left at zero gets no benefits. Where those inputs' own notes
    differ from these, follow these for Missouri.
    - Why the whole claim fails: the law takes away only wages earned between
      the two dates it names. But a claimant who fails has earned less than
      $1,600 in insured work since then (5 times the $320 maximum), and a claim
      needs at least $2,250 of insured wages in its base period. (For part of
      that figure § 288.030.1(22)(b) says only "total wages". The model counts
      insured wages, as the state agency's Eligibility page does: "from an
      insured employer".) Enter all the base-period wages; the model applies
      the limit.
    - Which earlier year: the latest Missouri one before this claim, however
      long ago, a combined-wage claim that Missouri paid included (20 C.F.R.
      § 616.8(a)). Count it even if it paid nothing, because the law asks about
      filing, not payment. If the claimant just stopped claiming, or later
      repaid the benefits, still count it. Only the latest one matters: pay
      earned since it was filed was also earned since any older one was.
    - Which not to mark: an application that set up no benefit year. Leaving
      out a year under another state's law is the model's choice. "Allowed" is
      not defined, so it is not settled whether a year counts if the claimant
      was disqualified for all of it. The model's choice is to count it.
    - Weekly benefit amount: the new claim's, which the model computes, before
      any cut for earnings. The model uses the amount that all the base-period
      wages give; the law does not say whether to leave out the wages at stake.
      unemployment_insurance_prior_weekly_benefit_amount is not used. If the
      state corrects the wages behind the new amount, enter the corrected ones
      in all the base-period inputs. The law does not settle that case, so this
      is the model's choice.
    - Days to count: pay earned from the day after the earlier claim was filed
      to the day the new one was filed. A benefit year begins on the Sunday of
      the week of filing, or earlier for good cause (8 CSR 10-3.010(2)), so
      leave out pay for work from that Sunday through the filing day. The law
      gives no last day; stopping at the new claim is the model's choice.
    - Two separate multiples: 5 for insured pay, which goes in the
      insured-wages input, and 10 for all pay, which goes in the other one.
      They do not combine. With a $90 weekly benefit amount, $400 of insured
      pay and $400 of other pay fail both the $450 and the $900 tests. With
      $500 of other pay, the $900 total passes.
    - Insured pay is gross pay, even if not yet received, for "employment in
      the service of an employer" (§ 288.030.1(21)) that Missouri's law covers,
      some of it done in other states (§ 288.034.2). Include commissions and
      bonuses; part-time work while drawing benefits; wages that are also in
      the new base period; and tips and severance pay, but only as far as the
      federal unemployment tax covers them (§ 288.036.1). Do not stop at the
      taxable wage base.
    - All pay is the insured pay plus pay from other jobs: those that only the
      law of another state, the District of Columbia, Puerto Rico or the
      Virgin Islands covers, those with an employer too small for Missouri's
      law to cover (§ 288.032.1), and those that § 288.034 leaves out of
      employment, such as work for a church, for one's child or spouse, and
      some farm and household work. If an employer of either of the last two
      kinds elected coverage under Missouri's law, and the state approved it,
      the pay is insured (§ 288.080.3).
    - The state agency's FAQ asks for more than 5 times, not at least 5, for
      wages earned in Missouri and 10 times for wages earned elsewhere, and
      counts only insured work. The model follows the statute.
    - A part-time job that never stopped: count pay earned in it since the
      filing. The law asks for wages "subsequently earned", not for a new job.
    - Pay to leave out: pay for work done by the filing day, even if it was
      paid later. Self-employment income is not insured pay (§ 288.034.5).
      Whether it counts toward the ten times is not settled; leaving it out is
      the model's choice.
    - Payments that § 288.036.1 says are not wages. Under an employer's plan
      for its employees or a class of them: medical or hospital costs of
      sickness or accident disability; death; and sickness or accident
      disability, though payments to the worker or dependents are left out only
      if received under a workers' compensation law. Also sickness, disability,
      medical or hospital payments made more than six calendar months after the
      last month worked for that employer; payments under or to an annuity plan
      that meets 26 U.S.C. § 404(a)(2); payments to or from a tax-exempt trust
      under § 401(a), unless they pay someone for working for the trust; the
      worker's Social Security tax, if the employer pays it without deducting
      it, for household or farm work; noncash pay for work outside the
      employer's trade or business, or for the farm and household work the
      section names; meals on the employer's premises for its convenience,
      unless the federal unemployment tax covers them; and cafeteria-plan
      payments that tax does not cover.
    - Not settled: when severance and back pay are "earned"; which side of the
      filing day vacation and holiday pay fall on, though the law counts them
      "for the week with respect to which it is payable"; and pay a worker
      chose to put into a retirement plan. The model counts whatever is
      entered.
    - Also not settled: pay earned before the earlier claim's base period ended
      but paid after it. The law does not take that pay away, so a claimant
      with at least $2,250 of insured wages left might still qualify. The
      model's choice is to apply the test to that claimant too.
    - Federal civilian and military work: on a claim based on it, count the
      service assigned to Missouri as insured. That is how the model reads 5
      U.S.C. §§ 8502(b) and 8521(b). For military service, enter the pay and
      allowances in the federal schedule that § 8521(a)(2) describes, not
      actual pay or basic pay alone; using that schedule for this test is also
      the model's reading. Use the pay grade at the latest discharge or
      release, and the schedule that applied when the first claim for the new
      benefit year was filed. On other claims, count federal work only in all
      pay, because § 288.034.12(7) leaves it out of employment; this too is
      the model's reading.
    - Other states' wages on a new combined-wage claim: count them as insured.
      This is the model's reading of 20 C.F.R. § 616.8(a).
    - Work after the new claim is filed does not count toward it. The model
      assumes that a claim refused under this test starts no benefit year and
      that the claimant can file again after earning enough. Neither is
      settled, and we found no rule that says when a new claim could be filed.
      On the first, the model reads § 288.030.1(3) to say no, because a later
      year needs someone who "is then an insured worker". To model a later
      claim, describe that claim, with the pay earned since.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges a new waiting week and gives a
    new maximum benefit in each one, whatever the claim has already used.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history as filed, and do not mark the claim's own benefit year as an
      earlier one.
    - Enter mo_ui_high_quarter_wages, mo_ui_second_high_quarter_wages and
      mo_ui_base_period_wages again for the new year. Unlike the claim history,
      they grow with incomes when carried over. That can raise the weekly
      benefit amount and with it this test, so a claimant who passed can fail.
      mo_ui_quarters_with_wages keeps the last number entered.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false,
      and the earlier value is lost. That includes the claim history and
      mo_ui_quarters_with_wages. So enter that input for all of them.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and mo_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. As the model reads the law, a claim refused
      under this test set up none, so keep the history from before it and add
      pay earned since. Enter every history input again, with false or zero for
      one that does not apply: each keeps the last value entered. Set the
      history inputs to false and zero only if no Missouri benefit year came
      before.
    - One of the two base-period tests asks for 1.5 times "the maximum taxable
      wage base" (§ 288.030.1(22)(b)). We read that as the base for the year of
      filing, but the model uses the simulated year's, which has fallen by $500
      a year since 2023. So for weeks in 2027 on a claim filed in 2026 it asks
      for $12,750 instead of $13,500, and for weeks in 2026 on a claim filed in
      2025, $13,500 instead of $14,250. It wrongly passes base-period wages
      from the lower figure to a cent below the higher one, if they are in at
      least two quarters and below 1.5 times the high quarter. Weeks in 2024
      and 2025 on a claim filed the year before have the same $750 gap.

    Not modeled: alternate and extended base periods, severance allocation
    across quarters, non-monetary eligibility (including less-than-full-time
    work in partial weeks), disqualifications, with the separate earnings that
    § 288.050 requires after one, wage credits canceled for concealing facts
    (§ 288.380.10), offsets (pensions, severance, workers' compensation),
    Extended Benefits, training extensions, work sharing, and interstate claim
    administration. The calculation uses the same weekly earnings for all
    claimed weeks and treats the modeled year as one benefit year.

    Microsimulation limitation: the wage, quarter and claim-history inputs
    default to zero or false and are not imputed in the national dataset, so
    the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Missouri unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "mo_ui_monetarily_eligible"
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.030",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.038",
        "https://revisor.mo.gov/main/OneSection.aspx?bid=47677&section=288.040",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.040",
        "https://revisor.mo.gov/main/OneSection.aspx?bid=33834&section=288.060",
        # Employers, covered work, wages, disqualifications, canceled wage credits
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.032",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.034",
        "https://revisor.mo.gov/main/OneSection.aspx?bid=33833&section=288.036",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.050",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.080",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.380",
        # The start of a benefit year, and the state agency's own pages
        "https://www.sos.mo.gov/cmsimages/adrules/csr/current/8csr/8c10-3.pdf#page=3",
        "https://labor.mo.gov/faqs/knowledge-base/how-eligibility-determined-0",
        "https://labor.mo.gov/des/unemployed-workers/eligibility",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mo.dolir.unemployment_insurance
        weekly_payable = person("mo_ui_weekly_payable", period)
        maximum_benefit_amount = person("mo_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Partial payments can continue beyond 20 weeks within the benefit year.
        weeks_claimed = clip(weeks_unemployed, 0, p.duration.max_claim_weeks)
        # The waiting week becomes compensable once the remaining balance is at
        # most one week's payment, which happens only when the claimed weeks
        # reach the maximum benefit amount.
        exhausts = weekly_payable * weeks_claimed >= maximum_benefit_amount
        paid_weeks = max_(weeks_claimed - p.duration.waiting_weeks, 0)
        return where(exhausts, maximum_benefit_amount, weekly_payable * paid_weeks)
