from policyengine_us.model_api import *


class la_ui(Variable):
    documentation = """
    Louisiana regular Unemployment Insurance, paid by Louisiana Works (formerly
    the Louisiana Workforce Commission).

    Louisiana has one base period of four quarters (R.S. 23:1472(4)) and no
    alternative or extended base period.

    Later benefit years. A claimant is disqualified if "he has not, subsequent
    to the beginning of the next preceding benefit year with respect to which
    he received benefits, had work and earned wages for insured work in an
    amount equal to whichever is the lesser of: (i) Three-thirteenths of wages
    paid to him during that quarter of his current base period in which such
    wages were highest; and (ii) Six times the weekly benefit amount applicable
    to his current benefit year" (R.S. 23:1601(9)(a)). Enter that history in
    unemployment_insurance_received_in_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The defaults
    describe a first claim. Where those inputs' own notes differ from these,
    follow these for Louisiana. A claimant marked as paid whose wages are left
    at zero gets no benefits. One who falls short gets none either, but failing
    this test does not change la_ui_weekly_benefit_amount, la_ui_weekly_payable
    or la_ui_maximum_benefit_amount. As the model reads R.S. 23:1472(6), a claim
    that meets the base-period tests and fails only this one still starts a
    benefit year, and the state's handbook says a claimant cannot file a new
    claim until it ends. A claim without the insured wages that R.S. 23:1600(5)
    requires (base-period wages of at least 1.5 times high-quarter wages) does
    not start a later benefit year. Whether one that falls short only of the
    $1,200 minimum does is not settled.
    - Which earlier year: the last one that paid benefits under Louisiana's
      law, a combined-wage claim that Louisiana paid included
      (20 C.F.R. § 616.8(a)). One partial payment is enough. A year that paid
      nothing, or in which the claimant served only the unpaid waiting week,
      does not trigger the test. If the most recent year paid nothing but an
      older one did, look past it: mark
      unemployment_insurance_received_in_prior_benefit_year true and count
      wages from the start of the year that paid. That is how the model reads
      "with respect to which he received benefits"; we found no decision on it.
      It rarely matters, because the new base period then falls wholly after
      the older year began, and its wages almost always meet this test.
    - Other earlier payments: R.S. 23:1472(5) defines benefits as money payable
      "as provided in this Chapter", so the model reads a year under another
      state's law as not counting. It counts a year in which Louisiana paid
      benefits based on federal service, because federal law pays them on the
      state's own terms (5 U.S.C. §§ 8502(b) and 8521(b)). Both are the model's
      readings. Whether a year counts if its benefits were later repaid is not
      settled.
    - Amount needed: 3/13 of la_ui_high_quarter_wages or 6 times
      the weekly amount at the start of this claim, whichever is less. The 3/13 is less only
      when high-quarter wages are below 26 times the weekly benefit amount. We
      found no rule on rounding it. The model rounds it up to a cent, because
      any less falls short of 3/13. Part (i) says "wages", not "wages for
      insured work"; using insured wages for both parts is the model's choice.
      If the state corrects the wages behind the claim (R.S. 23:1626(A)), enter
      the corrected la_ui_base_period_wages and la_ui_high_quarter_wages, and
      the test moves with them. Using the corrected amounts is the model's
      choice too. Louisiana does not use
      unemployment_insurance_prior_weekly_benefit_amount.
    - Wages to count: gross pay for work done since that year began, in jobs
      that Louisiana's unemployment insurance law covers. That year normally
      began on the Sunday of the week its claim was filed. If the state
      backdated the claim, it began with the week the state made the claim
      effective (R.S. 23:1472(6) and La. Admin. Code tit. 40, pt. IV, § 325).
      The statute says "earned", so include pay not yet received. Include
      part-time pay earned while drawing benefits and, for work done since that
      year began, commissions, bonuses, holiday pay and the cash value of
      noncash pay (R.S. 23:1472(20)(A)). The model reads "all remuneration for services" in
      that definition to include tips. Count a job done partly in another state
      if R.S. 23:1472(12) places it under Louisiana's law.
    - Wages to leave out: pay for work done before that year began, even if it
      was paid later; self-employment income (R.S. 23:1472(19)(b)); other work
      that Louisiana's law does not cover; and work covered only by another
      state's law. The last is the model's reading: other parts of R.S. 23:1601
      name other states' laws, and this test does not.
    - Payments that R.S. 23:1472(20)(C) says are not wages: under an employer's
      plan for employees generally or a class of them, payments for retirement,
      for sickness or accident disability, for related medical and hospital
      expenses, or for death, if the employee cannot take cash instead of the
      death benefit, assign it or cash it in; the worker's own federal payroll
      tax (the statute cites § 1400 of the Internal Revenue Code), if the
      employer pays it without deducting it; a sole proprietor's own pay; and
      cafeteria plan payments that federal law would not treat as wages
      (26 U.S.C. § 125).
    - Not settled: severance and other dismissal pay, vacation pay, WARN Act
      payments, and back pay for time not worked. The definition of wages names
      dismissal pay, vacation pay and WARN Act payments but leaves out
      "Dismissal payments which the employing unit is not legally required to
      make". R.S. 23:1601(7)(d)(i) treats vacation, dismissal and severance pay
      as wages "For purposes of this Section". But this test also asks for work
      and earnings since the earlier year began. A 1975 decision, under older
      wording, disqualified a retiree who drew a pension from the job he had
      left, because he had done no work since that year began (307 So. 2d 679).
      It did not decide the payments listed here. The model counts whatever is
      entered. A last paycheck for work done since that year began does count.
    - Federal civilian and military work: leave it out on an ordinary claim,
      except work for federal bodies that Congress lets states tax
      (R.S. 23:1472(12)(H)(V)). On a claim based on federal service assigned to
      Louisiana, count that service as if Louisiana's law covered it. That is
      how the model reads 5 U.S.C. §§ 8502(b) and 8521(b); whether other
      federal work counts on that claim is not settled. For qualifying military
      service (§ 8521(a)(1)), enter the pay and allowances in the federal
      schedule that § 8521(a)(2) describes, not actual pay or basic pay alone.
      Use the pay grade at the latest discharge or release, and the schedule
      that applied when the first claim for the new benefit year was filed.
    - Combined-wage claims that Louisiana pays: the model reads
      20 C.F.R. § 616.8(a) to count base-period wages that other states
      transferred, if they were earned since that year began. Whether later
      wages from those states count is not settled.
    - Work after the new claim is filed: count it, with no end date. The
      disqualification lasts "until such time as the claimant can demonstrate
      that he has had earnings as specified" (R.S. 23:1601(9)(b)). If later
      work is what meets the test, count in weeks_unemployed only the weeks
      from then on, the unpaid waiting week included: a week under this
      disqualification cannot be the waiting week (R.S. 23:1600(4)(c)). On its
      words the disqualification covers the earlier weeks; we found no decision
      on it.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      add any wages earned after the entry was made, and do not mark the
      claim's own benefit year as an earlier one. Enter the claim's start
      day as a negative number. The model then keeps last year's
      la_ui_high_quarter_wages and la_ui_base_period_wages, if the new year has
      no entry for them. Without that day they grow with incomes, as for a new
      claim. la_ui_second_high_quarter_wages always grows, but no formula reads it. Also
      enter the new year's own weeks_unemployed, which otherwise keeps the last
      number entered, and la_ui_gross_weekly_earnings, which grows with incomes
      when carried over, so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. If the claim
      described before it paid benefits, that claim's benefit year is now the
      earlier one. Enter again both history inputs that Louisiana reads: each
      keeps the last value entered. Set
      unemployment_insurance_received_in_prior_benefit_year to false and
      unemployment_insurance_insured_wages_since_prior_benefit_year to zero
      only if no earlier year paid benefits under Louisiana's law.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.

    Enter unemployment_insurance_benefit_year_start_day for the later
    benefit year, counting back from January 1 for a continuing claim.
    Only the requalification test uses that date. Zero or a blank keeps
    January 1. Payment still uses this year's weekly rate, which can be
    too high. Enter only the remaining weeks in weeks_unemployed, including
    any modeled waiting week. Enter zero if the claim is exhausted.
    For a continuing partial claim the model keeps a January 1 refusal
    if opening the claim at the annual rate would more than double the
    regular weekly benefit due after the earnings deduction. This limits
    payment error until the model can pay at the claim rate.

    Claims that run past January 1. Each calendar year is worked out on its
    own. The model charges a new waiting week and gives a new maximum benefit,
    whatever the claim has already used. It also uses the modeled year's
    maximum weekly benefit amount: $275 in 2025 and $282 from 2026, until a new
    one is added. We read the law as keeping the maximum in force when the
    claim was filed, because R.S. 23:1592(F) speaks of "individuals filing a
    new claim". On that reading, a claim that began in 2025 and is modeled in
    2026 has a weekly benefit amount $1 to $7 too high if its base-period wages
    are $27,600 or more. With a 2025 start entered, the test
    uses the lower of three-thirteenths of the high quarter and at most
    6 x $275 = $1,650, with two exceptions. With good cause a claim can be
    filed up to 7 days late, or 14 by mail, and still count from the week in
    which unemployment began (La. Admin. Code tit. 40, pt. IV, § 325(B)(2)). So
    a claim with a start on Sunday, December 14, 21 or 28, 2025 can have been
    filed in either year. The inputs don't show which, and where it matters the
    claim keeps the January 1 result. So do the claims with weekly earnings
    described above.

    Not modeled: non-monetary eligibility; disqualifications other than the
    test for a later benefit year in R.S. 23:1601(9), such as the separate work
    test after a work release program (R.S. 23:1601(11)); pension, severance,
    and workers' compensation offsets; Extended Benefits and training
    extensions; work sharing; wage-definition exclusions, which the wage inputs
    must already reflect; the average-weekly-wage cap (source amount
    unavailable); and claim-date-specific selection of the maximum weekly
    benefit amount for payment, or between 2026's pre- and post-August partial benefit
    rules and January/July duration determinations. Annual values use the
    partial benefit rule in force in August and the duration for claims filed
    in July. The program is modeled from 2025.

    Microsimulation limitation: the wage, quarter and claim-history inputs
    default to zero or false and are not imputed, so this program is inert in
    dataset runs unless users provide the direct claimant inputs through the
    household calculator.
    """

    value_type = float
    entity = Person
    label = "Louisiana Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "la_ui_monetarily_eligible"
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83608",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83614",
        # The test for a later benefit year: R.S. 23:1601
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83615",
        # Definitions, weekly benefit amount and corrections: R.S. 23:1472,
        # 23:1592 and 23:1626
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83555",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83605",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83636",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-40-SS-IV-325",
        "https://www.laworks.net/Downloads/UI/UIBenefitRightsInformation.pdf#page=3",
        "https://static.case.law/so2d/307/cases/0679-01.json",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.lwc.unemployment_insurance
        weekly = person("la_ui_weekly_payable", period)
        weeks = person("weeks_unemployed", period)
        mba = person("la_ui_maximum_benefit_amount", period)
        weeks_paid = max_(weeks - p.waiting_weeks, 0)
        # R.S. 23:1595(A) permits partial claimants to receive checks beyond the
        # initially computed week count, so only the dollar MBA caps benefits.
        return min_(weekly * weeks_paid, mba)
