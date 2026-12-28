from policyengine_us.model_api import *


class md_ui(Variable):
    documentation = """
    Annual Maryland regular Unemployment Insurance benefit.

    Uses standard base-period wages and the rules in effect at the start of the
    simulation year. Weekly earnings are held constant across the claimed
    weeks. The first eligible week is payable. Partial benefits may last beyond
    26 weeks.

    Later benefit years. "Except as provided in Subtitle 11 of this title, an
    individual who has received benefits in a benefit year is not eligible for
    benefits in a subsequent benefit year unless, after the beginning of the
    first benefit year, the individual earns wages for covered employment under
    this title that equal at least 10 times the weekly benefit amount for the
    subsequent benefit year" (§ 8-910). Subtitle 11 governs Extended Benefits,
    which are not modeled. A claimant who falls short gets no benefits, though
    failing this test does not change md_ui_weekly_benefit_amount. Enter that
    history in unemployment_insurance_received_in_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The defaults
    describe a first claim.
    - Which earlier year: the last one that paid benefits under Maryland's law,
      a combined-wage claim that Maryland paid included (20 C.F.R. § 616.8(a)).
      A year that paid only partial benefits counts. A year that paid nothing
      does not trigger the test. If the most recent year paid nothing but an
      older one did, look past it: mark
      unemployment_insurance_received_in_prior_benefit_year true and count
      wages from the start of the year that paid. Section 8-910 speaks of "a
      benefit year" and does not say which counts when several paid; using the
      last is the model's choice. So is leaving out a year under another
      state's law: § 8-101(e) defines benefits as money payable under
      Maryland's title. The law does not settle whether a year counts if its
      benefits were later repaid.
    - Weekly benefit amount: the new claim's, which the model computes, before
      any dependents' allowance. Section 8-910 does not mention the allowance,
      and § 8-804(a)(1) pays it "in addition to the weekly benefit amount in
      the schedule of benefits". COMAR 09.32.02.17A repeats the test in a
      chapter whose definition of the weekly benefit amount includes "any
      dependents' allowance" (09.32.02.02B(18)); read with it, the rule would
      ask for up to $400 more. The model follows the statute's schedule
      amount. If the state corrects the wages behind it, enter the corrected
      base-period inputs, and the test moves with them. That is the model's
      choice: § 8-910 does not say which amount applies after a correction.
      Maryland does not use
      unemployment_insurance_prior_weekly_benefit_amount.
    - Wages to count: wages for work done since that year began, in jobs that
      Maryland's unemployment insurance law covers, or that another state's
      law covers in that state. Section 8-910 names only Maryland's covered
      employment; COMAR 09.32.02.17C adds other states' insured work, and the
      model follows it. The rule does not name the District of Columbia,
      Puerto Rico or the Virgin Islands. Counting work insured there is the
      model's choice. The statute says "earns", so include wages not yet paid.
      Include part-time wages earned while drawing benefits, and wages that
      are also part of the new claim's base period. Commissions, and tips
      reported in writing to the employer, are wages (§ 8-101(z) and (aa)(2)).
      So is a bonus (§ 8-101(aa)(2)), but a later point leaves out one paid
      when a job ends. Including one paid while the job goes on is the model's
      choice.
    - First day: count work from the day that year took effect. It is the
      Sunday of the first week for which the valid claim was filed (§ 8-101(d)
      and COMAR 09.32.02.03E(1)). That is normally the week of filing. If the
      state backdated the claim (09.32.02.03D), use the earlier Sunday. A
      transitional claim's year begins on the day after the year before it
      ended (09.32.02.03E(2)).
    - Pay from the end of a job: leave out "Special pay, severance pay,
      vacation pay, holiday pay, or prior earnings paid to a claimant at or
      after separation from employment" (COMAR 09.32.02.17B). Special pay
      includes a bonus (09.32.02.14A), and severance pay includes dismissal
      pay and pay instead of notice (09.32.02.12A). The statute counts a bonus
      as wages without that limit (§ 8-101(aa)(2)). Following the rule, which
      is written for this test, is the model's choice. Holiday, vacation and
      special pay do count in md_ui_base_period_wages (09.32.02.15A), so the
      two amounts can differ.
    - Other pay to leave out: pay for work done before that year began;
      self-employment income; and pay for jobs that no state's unemployment
      insurance law covers. Maryland's law does not cover, for example, work
      for a spouse or child, or by a child under 21 for a parent (§ 8-215), or
      domestic work in a private home unless the employer paid at least $1,000
      in cash wages for such work in some quarter of the current or preceding
      calendar year (§ 8-211). Pay as an independent contractor is left out if
      the state is satisfied that the worker is free from control over the
      work, is customarily in an independent business of the same nature, and
      works outside the payer's usual course of business or places of business
      (§ 8-205(a)). If any of the three is missing, that section does not
      exclude the work.
    - Payments the statute does not treat as wages, also to leave out
      (§ 8-101(aa)(3)): payments under an employer's plan for employees
      generally or a class of them on account of retirement, sickness or
      accident disability under workers' compensation, medical or hospital
      expenses, death, dependent care excludable under 26 U.S.C. § 127 or
      § 129, or a cafeteria plan if they would not be wages outside one; what
      the employer pays for insurance, an annuity or a fund for those; sickness
      or disability payments made at least 6 calendar months after the last
      month the employee worked for the employer; payments from or to a trust
      under 26 U.S.C. § 401(a) or a qualifying annuity plan; an employee's own
      federal payroll tax that the employer pays without deduction for domestic
      service in a private home or farm labor; payments required from an
      employee under a state unemployment insurance law; non-cash pay for work
      outside the employer's trade or business; pay other than vacation or sick
      pay made after the month the employee turns 65, if the employee did not
      work for the employer in the period it pays for; supplemental
      unemployment plan payments; jury pay; and reimbursements up to the
      expenses incurred and accounted for.
    - Federal work: § 8-212(a) leaves work for the United States out of covered
      employment, but federal law pays a claim based on federal civilian or
      military service on the terms that would apply if that service and its
      pay were covered by the state's law (5 U.S.C. §§ 8502(b) and 8521(b)). So
      include federal wages for work done since that year began if the new
      claim itself uses federal wages. On such a claim, federal wages paid in
      the base period and assigned to Maryland also count in
      md_ui_high_quarter_wages, md_ui_base_period_wages and
      md_ui_quarters_with_wages. On any other claim, whether federal wages
      count toward this test is not settled. For military service,
      enter the pay and allowances in the federal schedule that § 8521(a)(2)
      describes, not actual pay or basic pay alone. Use the pay grade at the
      latest discharge or release, and the schedule that applied when the
      first claim for the new benefit year was filed.
    - Not settled: whether vacation, holiday or special pay, a bonus included,
      counts when it is paid while the job goes on, because the rule's words
      "at or after separation" may limit all five kinds of pay it lists or
      only the last; whether "prior earnings" covers a last paycheck for work
      done since that year began, which the statute's word "earns" supports
      counting; and back pay for time not worked. The model counts whatever is
      entered.
    - Work after the new claim is filed: neither the statute nor the rule sets
      an end date, so counting it is the model's choice. If later work is what
      meets the test, count in weeks_unemployed only the weeks from then on.
      Whether the earlier weeks become payable is not settled; leaving them out
      is the model's choice. The law also does not settle whether a claim that
      fails only this test starts a new benefit year.
    - Schedule: the one in effect on the first day of the benefit year applies
      throughout it (§ 8-803(c)). The model reads each simulated year's
      schedule instead. No claim is wrong today, because the schedule has not
      changed since March 4, 2012, but a new one would also reach claims that
      began before it.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      add to the total any wages earned since it was last entered, and do not
      mark the claim's own benefit year as an earlier one. Enter its
      md_ui_high_quarter_wages and md_ui_base_period_wages again too: unlike
      the wages since the earlier year, they grow with incomes when carried
      over, which can raise the weekly benefit amount and so the test. Also
      enter the new year's own weeks_unemployed, which otherwise keeps the last
      number entered, and md_ui_gross_weekly_earnings and
      md_ui_election_judge_weekly_earnings, which grow with incomes when
      carried over, so enter them even if they have not changed. These steps
      keep this test right, but not the payments: the model gives a new maximum
      benefit and up to 26 new weeks of dependents' allowance in each calendar
      year, whatever the claim has already used.
    - For a different claim, enter that claim's own history. If the claim you
      described before this one paid benefits, that claim's benefit year is
      now the earlier one. Enter every history input again, with false or zero
      for one that does not apply: each keeps the last value entered. Set the
      history inputs to false and zero only if no earlier year paid benefits
      under Maryland's law.

    Not modeled:
    Alternate and extended base periods, non-monetary eligibility (including
    work hours and work search), disqualifications, offsets (pensions,
    severance, workers' compensation and other deductible pay), tax and child
    support withholding, Extended Benefits, training extensions, work sharing,
    self-employment assistance, combined-wage claims, and claims
    administration. Tax-unit dependents proxy for supported children. The model
    approximates which parent claims the allowance and omits actual claim
    order, reassignment, and age or family changes within a benefit year. The
    annual model does not track individual benefit-year start dates or midyear
    policy changes.

    Microsimulation limitation: the wage, wage-quarter and claim-history inputs
    default to zero or false and are not imputed, so the program is inert in
    dataset runs.
    """

    value_type = float
    entity = Person
    label = "Maryland Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "md_ui_monetarily_eligible"
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-801.pdf#page=1",
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-803.pdf#page=19",
        # PDF pages 1-2
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-804.pdf#page=1",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8-808",
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-910.pdf#page=1",
        # Which year, amount and wages the § 8-910 test uses
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8-101&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8-205&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8-211&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8-212&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8-215&enactments=false",
        "https://regs.maryland.gov/us/md/exec/comar/09.32.02.02",
        "https://regs.maryland.gov/us/md/exec/comar/09.32.02.03",
        "https://regs.maryland.gov/us/md/exec/comar/09.32.02.12",
        "https://regs.maryland.gov/us/md/exec/comar/09.32.02.14",
        "https://regs.maryland.gov/us/md/exec/comar/09.32.02.15",
        "https://regs.maryland.gov/us/md/exec/comar/09.32.02.17",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.labor.unemployment_insurance
        weeks_claimed = max_(person("weeks_unemployed", period), 0)
        weekly_payable = person("md_ui_weekly_payable", period)
        allowance = person("md_ui_dependent_allowance", period)
        allowance_weeks = min_(weeks_claimed, p.mba.max_weeks)
        base_wba = person("md_ui_weekly_benefit_amount", period)
        gross_earnings = person("md_ui_gross_weekly_earnings", period)

        # Once the allowance ends, compare wages to the base weekly amount.
        base_weeks = where(gross_earnings < base_wba, weeks_claimed, allowance_weeks)
        base_weekly_payment = max_(weekly_payable - allowance, 0)
        maximum_benefit = person("md_ui_maximum_benefit_amount", period)
        base_payment = min_(base_weekly_payment * base_weeks, maximum_benefit)

        # § 8-804(e) keeps allowances outside the base account.
        allowance_payment = where(weekly_payable > 0, allowance * allowance_weeks, 0)
        return base_payment + allowance_payment
