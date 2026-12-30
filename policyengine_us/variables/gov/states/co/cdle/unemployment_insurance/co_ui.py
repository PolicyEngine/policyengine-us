from policyengine_us.model_api import *


class co_ui(Variable):
    documentation = """
    Annual Colorado regular Unemployment Insurance benefit.

    Implements monetary eligibility (§ 8-73-107(1)(e)), the $2,000 test for a
    later benefit year (§ 8-73-107(2)), weekly benefit calculations
    (§ 8-73-102), partial benefits (§ 8-73-103 and § 8-73-107(1)(f)), and the
    benefit-year dollar cap (§ 8-73-104). The former waiting week
    (§ 8-73-107(1)(d)) was repealed July 7, 2025.

    Later benefit years. "An individual who has received compensation during
    the individual's benefit year is required to have worked for an employer
    as defined in section 8-70-113 since the beginning of such year and to
    have earned at least two thousand dollars as remuneration for such
    employment in order to qualify for compensation in the next benefit year"
    (§ 8-73-107(2)). A claimant who falls short gets no benefits, but failing
    this test does not change co_ui_weekly_benefit_amount or
    co_ui_maximum_benefit_amount, because the test is not a condition for
    setting up the benefit year (§§ 8-70-111(2)(a) and 8-75-101(2)(a)(III)).
    Enter that history in
    unemployment_insurance_received_in_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The
    defaults describe a first claim. A claimant marked as paid whose wages are
    left at zero gets no benefits.
    - Which earlier year: the most recent one before this claim, if Colorado
      paid regular benefits for any week of it. Regular benefits include those
      paid to federal civilian employees and ex-servicemembers
      (§ 8-70-110(1)(a)). A combined-wage claim that Colorado paid counts too:
      the paying state applies its own law, except to an issue that a
      transferring state has already decided (7 CCR 1101-2, rule 13.2.9.1). A
      year that paid nothing does not trigger the test, such as one in which
      the claimant served only the former unpaid waiting week, or in which
      severance pay postponed every week (§ 8-73-110(1)).
    - Not settled about that year: if the most recent year paid nothing but an
      older one did, the model's choice is not to look past the unpaid year,
      so leave unemployment_insurance_received_in_prior_benefit_year false.
      This rarely matters, because the new base period then falls wholly after
      the older year began, and its $2,500 minimum already asks for more than
      $2,000. If the most recent year was under another state's law, leaving
      it out is also the model's choice: § 8-70-111 describes a year set up by
      a Colorado claim, though § 8-70-110(1)(a) defines regular benefits to
      include another state's. The law does not say whether a year counts if
      its benefits were later repaid, or if it paid only extended or
      work-sharing benefits.
    - Amount: a flat $2,000. Colorado does not use
      unemployment_insurance_prior_weekly_benefit_amount, and a correction to
      either year's weekly benefit amount does not change this test.
    - Pay to count: pay for covered work done since that year began. The
      statute says "earned", so include pay that is not yet paid. It asks for
      no break in work, so include pay from a job that never stopped and
      part-time pay earned while drawing benefits. Nothing in subsection (2)
      leaves out pay that is also part of the new base period, or a bonus for
      work done since that year began, so the model counts both. Include tips
      reported to the employer in writing (§ 8-70-141(1)(c)) and tips that the
      employer collects and redistributes, or uses to meet the minimum wage
      (rules 3.2.2 to 3.2.4).
    - Covered work: the statute asks for a covered employer. Subsection (2)
      does not say "insured work", as § 8-73-107(1)(e) does, so whether the job
      itself must be covered is not settled in express words. Leaving out a job
      that §§ 8-70-126 to 8-70-140.7 exclude, such as a student's job at the
      college they attend (§ 8-70-131), other than the federal service
      described below, is the model's choice, because § 8-70-103(11) defines
      "employment" without those jobs.
    - First day: that year normally began on the Sunday before the claim was
      filed, for a claim filed on Monday to Wednesday, or on the Sunday after,
      for one filed on Thursday to Saturday (rule 2.3.5). That rule does not
      list a Sunday filing; rule 2.3.2 points to the same day. Count work from
      that Sunday, not from the filing date. A claimant who was called back to
      work and laid off again before a benefit year ended goes on with that
      year, so this test does not apply again. If it had ended, the pay from
      the recall counts toward the test for the next one.
    - Pay to leave out: self-employment income (§ 8-70-140.8); pay for work
      done before that year began, even if it was paid later; and, as the
      model reads the statute, severance from a job that ended before that
      year began. Leaving out work covered only by another state's law is the
      model's choice. In a 2013 premium case, the court held that coordinators
      working in other states were not covered, because the laws of the states
      where they worked and lived would have covered them (2013 COA 175, as
      the statute's annotations summarize it).
    - Payments that are not wages: § 8-70-142(1) lists workers' compensation;
      employer-plan payments for medical costs or death; sick pay more than
      six calendar months after the last month worked; listed retirement,
      annuity, deferred-compensation and cafeteria-plan amounts; an employee's
      payroll tax that the employer pays for domestic or farm work; deductible
      moving costs; employer-plan payments when a job ends because of death or
      retirement for disability, unless they would have been paid anyway;
      noncash pay for farm work or for work outside the employer's trade
      (§ 8-70-141(1)(a) leaves out noncash pay for domestic work too);
      tax-free group legal, education, dependent-care, meals and lodging
      benefits; payments to survivors after the year of death; Guard or
      reserve duty of up to 72 hours a month and about two weeks of annual
      training; employer contributions to SIMPLE retirement plans and medical
      savings accounts; and supplemental unemployment plans with no lump-sum
      option. Jury pay is not wages either (§ 8-73-107(1)(c)(I)(D)). These
      rules define "wages", and subsection (2) counts "remuneration", which it
      does not define. Leaving these payments out is the model's choice. But
      § 8-70-141(1)(b)(IV) counts as wages any payment that the Federal
      Unemployment Tax Act's definition of wages includes.
    - Not settled: severance from a later job, unused vacation, and back pay
      for time not worked. In a 1957 case about whether a laid-off worker was
      unemployed, the court held that a separation allowance under a union
      contract was wages, because it rested on length of service and weekly
      pay and was legally owed. It also held that the allowance was for work
      before the separation, so it did not block benefits (134 Colo. 481, as
      the same annotations summarize it). For back pay, § 8-73-110(2) only
      requires the claimant to repay benefits. The model counts whatever is
      entered.
    - Federal work, and wages moved to Colorado from another state: not
      settled. State law leaves federal service out of employment (§§ 8-70-130
      and 8-70-134), but a claim based on it is paid on the state's own terms,
      as if the service assigned to Colorado were covered (5 U.S.C. § 8502(b)).
      That supports counting it on such a claim. For military service, enter
      the pay and allowances in the federal schedule that 5 U.S.C. § 8521(a)(2)
      describes, not actual pay or basic pay alone. Use the pay grade at the
      latest discharge or release, and the schedule that applied when the first
      claim for the new benefit year was filed. Section 8-72-110(2)(b)(I) lets
      interstate arrangements treat another state's pay as wages for insured
      work, which supports counting wages moved to Colorado. The model counts
      whatever is entered.
    - Work after the new claim is filed: the statute gives a start and no end,
      so count it. That is the model's choice. It fits § 8-73-101(2), under
      which eligibility is "determined weekly". If later work is what meets the
      test, count in weeks_unemployed only the weeks after the total reaches
      $2,000. In the calendar year the claim began, keep
      co_ui_claim_start_month at the month the benefit year began. Whether the
      earlier weeks become payable is not settled; leaving them out is the
      model's choice.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      add pay earned since then to the total, and do not mark the claim's own
      benefit year as an earlier one. For a different claim, enter that claim's
      own history: if the claim entered before it paid benefits, that claim's
      benefit year is now the earlier one. Enter every history input again,
      with false or zero for one that does not apply: each keeps the last value
      entered. Set the history inputs to false and zero only for a first claim,
      or if the most recent earlier year paid no Colorado benefits. With
      several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.
    - Each calendar year is still worked out on its own. For a claim that
      continues past January 1, the model charges no waiting week, but it
      gives a new maximum benefit amount, whatever the claim has already used.
      Enter the claim's original co_ui_base_period_wages,
      co_ui_high_quarter_wages, co_ui_second_high_quarter_wages and
      co_ui_highest_consecutive_two_quarter_wages again, all four: unlike the
      claim history, they grow with incomes when carried over, which can
      change the weekly benefit amount and the § 8-73-107(1)(e) test, though
      not this one. Also enter the new year's own weeks_unemployed, which
      otherwise keeps the last number entered, and co_ui_gross_weekly_earnings,
      which grows with incomes when carried over, so enter it even if it has
      not changed.
    - The weekly caps can also be wrong in that later year. A claim keeps the
      caps in force when its benefit year began (§ 8-73-102(3)), but the model
      reads the later year's: those of January 1, or those of July 1 if
      co_ui_claim_start_month is 7 or more. If the claim began in July to
      December, set that input to zero for the later year, which gives the
      right caps. If it began in January to June and the caps changed that
      July, the model uses the new ones, and no start month corrects that. The
      $2,000 test does not depend on the caps.

    Not modeled: the C.R.S. 8-70-103(1.5) alternative base period (the last
    four completed calendar quarters; Colorado has no longer base period);
    non-monetary eligibility (including the weekly hours-of-work restriction);
    disqualifications; the 53-week benefit year where base periods would
    overlap (§ 8-70-111(1)); pension, severance, workers' compensation and
    other offsets; Extended Benefits, training extensions, work sharing,
    seasonal employment restrictions and interstate/combined-wage claims.
    The model represents one benefit year, with constant weekly earnings
    and the claim beginning in the modeled year; it does not track
    individual claim weeks. An earlier benefit year matters only through the
    two claim-history inputs above.
    Weekly benefit maxima start July 1, 2024, so benefit years beginning
    earlier are not supported; for claims established before the waiting
    week's repeal, the model does not deduct the waiting week.

    Microsim limitation: the wage and claim-history inputs feeding this
    program default to zero or false and are not imputed in the national
    dataset, so the program is inert in dataset runs and produces benefits
    only when the inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Colorado unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "co_ui_monetarily_eligible"
    reference = (
        # PDF pages 1250, 1318-1320, 1325, 1333-1334.
        "https://olls.info/crs/crs2026-title-08.pdf#page=1250",
        "https://content.leg.colorado.gov/agencies/office-legislative-legal-services/notices-revisor-statutes",
        # § 8-73-107(2)
        "https://olls.info/crs/crs2026-title-08.pdf#page=1334",
        # §§ 8-70-140.8, 8-70-142 and 8-75-101
        "https://olls.info/crs/crs2026-title-08.pdf#page=1290",
        "https://olls.info/crs/crs2026-title-08.pdf#page=1295",
        "https://olls.info/crs/crs2026-title-08.pdf#page=1430",
        # The other sections of title 8 named above, and the annotations that
        # summarize the two decisions
        "https://olls.info/crs/crs2026-title-08.htm",
        # 7 CCR 1101-2: rules 2.3.2 and 2.3.5, 3.2.2 to 3.2.4, and 13.2.9.1
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11937&fileName=7%20CCR%201101-2#page=12",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11937&fileName=7%20CCR%201101-2#page=13",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11937&fileName=7%20CCR%201101-2#page=21",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11937&fileName=7%20CCR%201101-2#page=48",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        weekly_payable = person("co_ui_weekly_payable", period)
        maximum_benefit_amount = person("co_ui_maximum_benefit_amount", period)
        p = parameters(period).gov.states.co.cdle.unemployment_insurance.mba
        weeks_paid = clip(person("weeks_unemployed", period), 0, p.benefit_year_weeks)
        # Section 8-73-104 limits the benefit balance, not the number of
        # partial-benefit payments. The full-benefit equivalent cap is 26 weeks.
        # Section 8-73-101(1) rounds even the last payment down to whole dollars.
        return np.floor(min_(weekly_payable * weeks_paid, maximum_benefit_amount))
