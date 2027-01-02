from policyengine_us.model_api import *


class ri_ui(Variable):
    documentation = """
    Annual Rhode Island regular unemployment insurance benefit.

    Enter ri_ui_second_high_quarter_wages directly, including zero for a
    single paid quarter. A blank or negative uses the lowest feasible rate
    unless exactly two quarters had wages and ri_ui_two_quarters_with_wages
    confirms that the remaining wages form one valid quarter.

    For shared dependents under 18, enter both Sunday starts in
    unemployment_insurance_benefit_year_start_day. Confirm each spouse's
    ri_ui_consecutive_claim_weeks if claimed weeks run without gaps from
    that start. With different starts and both schedules wholly in the year,
    the earlier claimant has priority only in common paid weeks. Otherwise
    assume simultaneous claims with head priority. Repeat both confirmations
    each year they apply. The partial-week calculation
    prorates the unrounded full allowance and rounds down once
    (§ 28-44-6(b)(1), (b)(4), (b)(5)).

    Waiting week: § 28-44-14(a) lets a week serve only if the claimant is
    totally unemployed in it or "has earned remuneration for services
    performed in an amount less than his or her weekly benefit rate". The
    model applies one weekly earnings amount to every week, including the
    waiting week, so earnings at or above the rate pay nothing.

    Later benefit years. "[N]o otherwise eligible individual who has received
    benefits in a preceding benefit year shall be eligible to receive benefits
    in a succeeding benefit year unless the individual, subsequent to the
    beginning of the preceding benefit year, has earned wages for performing
    services in employment for one or more employers subject to chapters 42 —
    44 of this title amounting to at least eighty (80) times the minimum hourly
    wage as defined in chapter 12 of this title" (§ 28-44-11(b)(2)). Enter that
    history in unemployment_insurance_received_in_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The defaults
    describe a first claim. Where those inputs' own notes differ from these,
    follow these for Rhode Island. A claimant marked as paid whose wages are
    left at zero gets no benefits. A claimant who falls short gets no benefits
    and no dependents' allowance. Failing this test does not change
    ri_ui_weekly_benefit_amount.
    - Which earlier year: the last one that paid benefits under Rhode Island's
      law, a combined-wage claim that Rhode Island paid included (20 C.F.R.
      § 616.8(a)). One partial payment is enough. The state's FAQ applies the
      test to anyone with "a previous claim"; the model follows the statute, so
      a year that paid nothing, or in which the claimant served only the unpaid
      waiting week, does not trigger it. If the most recent year paid nothing
      but an older one did, look past it: mark
      unemployment_insurance_received_in_prior_benefit_year true and count
      wages from the start of the year that paid. The law does not settle that
      case, so this is the model's choice. It rarely matters, because the new
      base period then falls wholly after the older year began and already
      needs more wages than this test.
    - When the later year can begin: a benefit year lasts 52 weeks, or 53 if a
      new claim would otherwise overlap a quarter of the earlier claim's base
      period, and a new one cannot begin before the Sunday after it ends
      (§ 28-42-3(7)). Until then there is no later benefit year to enter.
    - Other earlier payments: § 28-42-3(4) defines benefits as money payable
      "as provided in these chapters". The model reads that to take in
      work-sharing and extended benefits, and to leave out Temporary Disability
      Insurance and benefits under another state's law. It counts a year in
      which Rhode Island paid benefits based on federal civilian or military
      service, because federal law pays them on the state's own terms (5 U.S.C.
      §§ 8502(b) and 8521(b)). That is the model's reading. Whether a year
      counts if its benefits were later repaid is not settled.
    - Amount: $1,200 in 2025, $1,280 in 2026 and $1,360 from 2027, which is 80
      times the general minimum hourly wage in § 28-12-3. Chapter 12 also sets
      lower rates for some workers and does not say which rate this test means.
      The model reads it as the general one, as the state's FAQ does. Nor does
      the law say which date's wage applies.
      The model uses the wage when the benefit year began for this test
      and January 1 for the base-period tests in § 28-44-11(b)(1). That
      is the model's choice. The state's FAQ likewise uses one current wage for
      all of them. For a claim filed in January before the year's first Sunday,
      the benefit year began in December, and no source found says which wage
      applies. The test does not use
      unemployment_insurance_prior_weekly_benefit_amount, so a
      correction to it changes nothing.
    - Wages to count: pay for work done since that year began, in jobs that
      Rhode Island's unemployment insurance law covers. That year began on the
      Sunday of the week its claim was filed, or earlier if the state backdated
      the claim for good cause (260-RICR-40-05-1 § 1.18(C)). The statute says
      "earned", so include pay not yet received. Include part-time pay earned
      while drawing benefits and, for that work, commissions, bonuses, tips and
      the cash value of noncash pay (§ 28-42-3(29)). Count a job done partly in
      another state if § 28-42-4 places it in Rhode Island.
    - Wages to leave out: pay for work done before that year began, even if it
      was paid later; self-employment income (§ 28-42-8(15)); work covered only
      by another state's law; and other work that § 28-42-8 exempts, such as
      some church, family and student work. Count exempt work if the employer
      elected to cover it, from the date in the state's written approval
      (§ 28-42-12).
    - Payments that § 28-42-3(29) says are not wages: under an employer's plan
      for employees generally or a class of them, payments for retirement, for
      sickness or accident disability, for related medical and hospital
      expenses, or for death, the last only if the employee cannot take cash
      instead, assign the benefit or cash it in; the employee's Social
      Security and Medicare tax, or a payment that chapters 42 to 44 require
      from the employee, if the employer pays it without deducting it; amounts
      paid under a cafeteria plan (26 U.S.C. § 125); and pay from one employer
      above the taxable wage base in a calendar year. That list is written for
      the contribution sections, and whether it reaches this test is not
      settled. The model's choice is to leave out all but the last: do not stop
      counting at the taxable wage base.
    - Not settled: severance, vacation and holiday pay, other pay after a job
      ends, and back pay for time not worked. This test asks for wages earned
      "for performing services". In the cases they describe, 260-RICR-40-05-1
      §§ 1.22, 1.29, 1.34 and 1.35 treat the first four as wages, mostly
      assigned to the last day of work, but not severance or other late pay
      that comes more than six calendar months after the last month worked.
      They speak of the base period, not of this test. We found no source on
      back pay. The model counts whatever is entered. A last paycheck for work
      done since that year began does count.
    - Federal civilian and military work: leave it out on an ordinary claim,
      except work for federal bodies that Congress lets states tax
      (§ 28-42-8(3) and (5)). On a claim based on federal service assigned to
      Rhode Island, count that service as if Rhode Island's law covered it.
      That is how the model reads 5 U.S.C. §§ 8502(b) and 8521(b); no Rhode
      Island source found says so. For qualifying military service
      (§ 8521(a)(1)), enter the pay and allowances in the federal schedule that
      § 8521(a)(2) describes, not actual pay or basic pay alone. Use the pay
      grade at the latest discharge or release, and the schedule that applied
      when the first claim for the new benefit year was filed.
    - Combined-wage claims that Rhode Island pays: the model reads 20 C.F.R.
      § 616.8(a) to count base-period wages that other states transferred, if
      they were earned since that year began. Whether other wages from those
      states count is not settled.
    - Work after the new claim is filed: the statute gives a start and no end,
      so count it. That is the model's choice. Another reading would stop at
      filing: the state decides "promptly" on the claim whether the claimant
      meets § 28-44-11 (§ 28-44-39(a)(1)(i)), and a valid claim needs
      base-period wages that meet that section (260-RICR-40-05-1 § 1.18(B)).
      If later work is what meets the test, count in weeks_unemployed only the
      weeks from then on, the unpaid waiting week included. Whether the earlier
      weeks become payable is not settled, nor is whether a claim that fails
      this test starts a benefit year. If the claimant files again, enter the
      base period of that filing.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      add any wages earned after the entry was made, and do not mark the
      claim's own benefit year as an earlier one. Enter the claim's original
      ri_ui_high_quarter_wages, ri_ui_second_high_quarter_wages and
      ri_ui_base_period_wages again, all three: unlike the claim history, they
      grow with incomes when carried over, which can change the weekly benefit
      amount and the § 28-44-11(b)(1) tests. Enter that year's own
      weeks_unemployed and ri_ui_gross_weekly_earnings too. The earnings also
      grow when carried over, which can lower the payments.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another takes the default,
      and the earlier value is lost. That includes the claim history. So enter
      that input for all of them.
    - For a different claim, enter that claim's own history. If the claim
      described before it paid benefits, that claim's benefit year is now the
      earlier one. Enter every history input again, with false or zero for one
      that does not apply: each keeps the last value entered. Set the history
      inputs to false and zero only if no earlier year paid benefits under
      Rhode Island's law.

    Enter unemployment_insurance_benefit_year_start_day for the later
    benefit year, counting back from January 1 for a continuing claim.
    The weekly maximum uses starts within the period. For it and for
    requalification, zero or a blank keeps January 1. A continuing claim
    still uses January's rate, which can be
    too high. Enter only the remaining weeks in weeks_unemployed, including
    any modeled waiting week. Enter zero if the claim is exhausted.
    If weekly earnings are at or above the claim's own weekly amount, the claim
    keeps the January 1 result. A waiting week needs earnings below that amount
    (§ 28-44-14(a)), and no input shows whether the claimant has served one.

    Claims that run past January 1. Each calendar year is worked out on its
    own. The model charges a new waiting week and gives a new maximum benefit,
    whatever the claim has already used, and it applies the new year's minimum
    wage and weekly minimum and maximum.
    - A 2025 start entered in 2026 requires 80 x $15 = $1,200 for
      requalification. A 2026 start entered in 2027 requires $1,280. Claims
      with the high earnings described above keep $1,280 and $1,360.
      The earliest wage available is the 2025 wage. The other wage tests
      can still refuse continuing claims. For example, a 2026 claim with
      two $3,200 quarters and no other wages fails the 2027 minimums.
    - The weekly minimum ($77 in 2025, $82 in 2026 and $87 from 2027) raises no
      payment. A claim with enough wages to pass a year's wage tests already
      has a weekly benefit amount at or above that year's minimum.
    - The weekly maximum is set for benefit years that begin from July 1 to
      June 30 (§ 28-44-6(a)(6)). A benefit year that began in January to June
      2026 has a $745 maximum, but its 2027 weeks are modeled at $777.
      The date that matters is
      the Sunday the benefit year began, not the day the claim was filed: for a
      claim filed July 1 to 4, 2026, that is June 28, so the maximum is $745.
    - For weeks after June 30, 2029, benefits fall once weekly earnings pass
      20% of the weekly benefit rate, instead of 50% (§ 28-42-3(26)). The model
      uses the January 1 rule for the whole calendar year, so it applies the
      50% to all of 2029.

    Not modeled: alternate and extended base periods; non-monetary eligibility;
    disqualifications; pension, severance, and workers' compensation offsets;
    Extended Benefits and training extensions; work sharing; lag-day benefits;
    dependency/custody adjudication; the § 28-44-7 rounding of partial-week
    wages up to the next dollar for weeks after June 30, 2029 (whole-dollar
    earnings are unaffected); and the natural-disaster or state-of-emergency
    waiting-week waiver. In own_children_in_household, include all your
    children at home, including stepchildren and adults on other returns.
    After accounting for known children, the model uses the remaining
    count for possible minor stepchildren before an unmarried partner's
    qualifying adult children. With an open parent slot, an adult at
    least 12 years younger can use a report unless identified as a sibling.
    Enter ri_ui_court_appointed_ward for a minor ward.
    For adult children the model uses a parent link, permanent and total
    disability and no wages as a proxy for inability to earn wages.

    Years before 2025: the minimum wage and the lowest weekly amount start in
    2025, and the rules for earnings in a claimed week start in May 2021.
    The model uses these first values for earlier years too. Weekly
    maximums are available each July from 2018. The July 2016 and 2017
    amounts remain unverified, so the model carries forward the July 2012
    maximum of $566 until July 2018.

    Microsimulation limitation: second-highest quarter wages default to
    unreported. Other wage and claim-history inputs default to zero or false
    and are not imputed, so this program is inert in
    dataset runs unless its direct inputs are supplied through the household
    calculator.
    """

    value_type = float
    entity = Person
    label = "Rhode Island Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-9.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-14.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-7.htm",
        # The test for a later benefit year, and the minimum wage it uses
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-11.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-12/28-12-3.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-39.htm",
        # Benefits, benefit years and wages; covered and exempt work
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-42/28-42-3.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-42/28-42-4.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-42/28-42-8.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-42/28-42-12.htm",
        # 260-RICR-40-05-1: §§ 1.18, 1.22, 1.29, 1.34 and 1.35
        "https://rules.sos.ri.gov/Regulations/part/260-40-05-1",
        # The state's FAQ
        "https://dlt.ri.gov/individuals/unemployment-insurance/unemployment-insurance-faq",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
    defined_for = "ri_ui_monetarily_eligible"

    def formula(person, period, parameters):
        mba = person("ri_ui_maximum_benefit_amount", period)
        # § 28-44-9 caps total benefit dollars, not the count of paid weeks.
        # Dependents' allowances are expressly in addition to that total, so
        # the cap applies to the weekly benefit before the allowance.
        base_weekly = person("ri_ui_weekly_base_payable", period)
        # The weekly payable amount adds the allowance, prorated for a partial
        # week and rounded down under § 28-44-6(b)(1) and (b)(4).
        weekly = person("ri_ui_weekly_payable", period)
        dependent_weekly = weekly - base_weekly
        payable_weeks = person("ri_ui_payable_weeks", period)
        base_total = min_(base_weekly * payable_weeks, mba)
        # § 28-44-6(b)(1) pays the allowance for each week in which benefits
        # are payable, so it stops once the maximum benefit amount is used up.
        # A final week paid only the rest of that amount still counts as one.
        allowance_weeks = person("ri_ui_dependent_allowance_weeks", period)
        return base_total + dependent_weekly * allowance_weeks
