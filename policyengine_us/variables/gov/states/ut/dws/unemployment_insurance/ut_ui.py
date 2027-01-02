from policyengine_us.model_api import *


class ut_ui(Variable):
    documentation = """
    Annual Utah regular Unemployment Insurance benefit.

    Utah Code § 35A-4-401(2)(a)(ii) sets the weekly benefit amount at 1/26 of
    high-quarter wages minus $5, disregarding any fraction of $1, and
    § 35A-4-401(2)(b)(ii) caps it at 62.5% of the insured average fiscal year
    weekly wage minus $5, which the model takes from the maximum DWS
    publishes. Section 401(3) pays the weekly amount less earnings in excess
    of 30% of it, disregarding any fraction of $1. Section 401(4) sets the
    benefit-year entitlement at the weekly amount times potential duration,
    floor(floor(27% of base-period wages) / weekly amount), from 10 through
    26 weeks. It limits the total amount, not the count of paid weeks, so a
    partial claimant can draw reduced payments for more weeks than the
    potential duration until the entitlement is used up or the benefit year
    ends. Section 403(1)(d) leaves the first otherwise eligible week unpaid.
    Monetary eligibility needs base-period wages of at least the monetary
    base period wage requirement and 1.5 times high-quarter wages
    (§ 35A-4-403(1)(f)(i), R994-401-201(5)), and wages in at least two
    quarters, the DWS test that § 35A-4-403(1)(f)(i) implies. A claimant paid
    in the preceding benefit year must also meet the test for a later benefit
    year below.

    Years: DWS publishes the maximum weekly benefit and the monetary
    requirement for benefit years beginning January 1 through December 31. The
    model has both from 2014 on and reads them for the year in which the claim
    took effect. Everything else is read on January 1. DWS had not published its
    2027 benefit schedule by December 10, 2026, so 2027 and later runs carry the
    2026 maximum ($806) and monetary requirement ($5,500) forward. DWS's
    published 2027 taxable wage base of
    $52,700 (75% of the insured average fiscal year wage, § 35A-4-208(2))
    implies a 2027 requirement of $5,700 under § 35A-4-201(16).

    One claim per year: inputs describe one claim with weeks in the simulated
    calendar year.

    Base period. ut_ui_base_period_wages, ut_ui_high_quarter_wages and
    ut_ui_quarters_with_wages describe the base period that applies to the
    claim: the regular one or, for a claimant without enough wages in it, the
    alternate one, the last four completed calendar quarters
    (§ 35A-4-201(1)(a)-(b)). The tests and the benefit formulas are the same
    for both. The caller works out which one applies, as
    ut_ui_base_period_wages explains; the model does not compare them.

    Other inputs: ut_ui_gross_weekly_earnings describes one representative
    claimed week and applies to every claimed week. weeks_unemployed counts
    claimed weeks of unemployment, the waiting week included, which the model
    deducts. A week of full-time work (generally 40 hours, R994-207-102(1)(a))
    is not a week of unemployment under § 35A-4-207(1)(a), so leave such weeks
    out of weeks_unemployed; the model has no hours input.

    Later benefit years. A person "applying for benefits in a successive
    benefit year" needs "subsequent employment since the effective date of the
    preceding benefit year equal to at least six times the individual's weekly
    benefit amount, in insured work" (§ 35A-4-403(1)(g)(i)). R994-403-104g
    adds that the amount is that "of the original or subsequent claim,
    whichever is lower", that vacation pay, severance pay and bonuses don't
    count, and that the test does not apply "if the claimant did not receive
    benefits during the preceding benefit year". Enter that history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The defaults
    describe a first claim. Where those inputs' own notes differ from these,
    follow these for Utah. A claimant who falls short, or is marked as paid
    with wages left at zero, gets no benefits, but failing this test does not
    change ut_ui_weekly_benefit_amount.
    - Which earlier year: the latest Utah one before this claim, however long
      ago. Mark it as paid if Utah paid any benefits in it, even one partial
      payment, on a combined-wage claim too (R994-106-103(5)). The statute does
      not say that the earlier year must have paid; the model follows the rule.
      A year in which the claimant served only the unpaid waiting week paid
      nothing.
    - A canceled claim: skip it and use the benefit year before it, if any.
      R994-403-102a(1) bars another regular Utah claim for 52 weeks "unless
      the claim is canceled", which the model reads to mean that a canceled
      claim leaves no benefit year. A claim that the claimant only stopped
      using was not canceled, so its year still counts as the latest one.
    - If the latest year paid nothing but an older one did, leave the input
      false. The statute and the rule both speak of "the preceding benefit
      year", which the model reads as the one just before. We found no decision
      on this.
    - Not settled about that year, so these are the model's choices. If it was
      under another state's law, skip it and use the latest Utah one, because
      § 35A-4-201(3) defines benefits as payments "as provided in this
      chapter". If its benefits were based on federal service, count it (5
      U.S.C. §§ 8502(b) and 8521(b)). If its benefits were later repaid, count
      it, unless the claim itself was canceled (R994-403-102a(2)).
    - Weekly benefit amounts: the model compares the prior amount entered with
      the new one it computes. Enter the full prior amount, before any cut for
      earnings. If you leave it at zero, the model uses the lower of the new amount
      and the highest maximum in force from 2013 to 52 weeks before this claim
      began, the latest day on which the earlier one can have begun. That is the
      model's choice. With the right start day it can make the test too strict
      but not too easy. If the state corrected an
      amount, enter the corrected one, or the corrected wages behind the new
      one; the law does not settle that case, so this is also the model's
      choice.
    - Pensions: a pension from a base-period employer, but not Social Security,
      lowers the weekly benefit amount itself (§ 35A-4-401(2)(c)-(d)). The
      model does not lower the new amount, so the test can be too strict for
      such a claimant. If a pension changed the prior amount during that year,
      which figure counts is not settled; the model's choice is the last one.
    - First day: count work from the day the earlier claim took effect,
      normally the Sunday of the week it was filed, or earlier if the state
      backdated it for good cause (R994-403-101a(2)).
    - Pay to count: gross pay for work done since then in jobs covered by the
      unemployment insurance law of any state or the federal government
      (R994-201-101(9), § 35A-4-106(1)(c)(i)). Include part-time work while
      drawing benefits, commissions, tips accounted for to the employer
      (R994-208-102(3)) and pay that is also in the new base period. The rule
      says "earnings", which the model reads to include pay not yet received.
      Do not stop at the taxable wage base.
    - A part-time job that never stopped: count work done in it since that day.
      The statute and the rule ask for work after the earlier claim took
      effect, not for a new job. That is the model's reading.
    - Pay to leave out: "Vacation, severance pay, or a bonus cannot be used to
      requalify" (R994-403-104g(2)(b)), even for work done since that day. Also
      leave out pay for work done before that day, even if paid later;
      self-employment income (R994-208-103(10)); and work that no unemployment
      insurance law covers, which can include work for a church or close
      family, casual work, and real estate sales paid only by commission
      (§ 35A-4-205). The model also leaves out railroad work, which
      § 35A-4-205(1)(b) exempts.
    - Payments that § 35A-4-208(5) says are not wages: employer-plan payments
      for medical or hospital costs, for death, or for sickness or accident
      disability, the last only under a workers' compensation law if paid to
      the employee or dependents; sickness, disability or medical payments made
      more than six calendar months after the last month worked; the employee's
      Social Security tax, if the employer pays it without deducting it, for
      farm work or work in the employer's home; payments to or from the
      retirement plans it lists; and some cafeteria-plan payments. The
      retirement item has exceptions, which do count: pay for services to the
      plan's trust, § 408(k)(6) contributions to a simplified pension, and
      § 403(b) purchases through a salary reduction. We did not establish how
      the item treats pay that a worker chose to put into a § 401(k) plan. The
      model counts whatever is entered. R994-208-103 leaves out
      others, such as repaid expenses under an accountable plan and meals and
      lodging for the employer's convenience. Leaving out here what is not
      wages is the model's reading of "earnings from covered employment".
    - Not settled: holiday, sick and other paid time off, back pay for time not
      worked, pay in lieu of notice, and extra pay for staying until a job is
      done. The rule does not name them, but it says that "actual services must
      have been performed", which points to leaving out pay for time not
      worked. The model counts whatever is entered.
    - Federal work: civilian work counts, whatever the new claim is based on.
      Active duty in a full-time military branch counts if the claimant was
      honorably discharged after completing a first full term of service, or if
      the separation meets 5 U.S.C. § 8521(a)(1)(B)(ii)(I)-(IV) and 20 C.F.R.
      part 614 (R994-201-101(9)). For it, enter the pay and allowances in the
      federal schedule that § 8521(a)(2) describes, not actual pay or basic pay
      alone. Use the pay grade at the latest discharge or release, and the
      schedule that applied when the first claim for the new benefit year was
      filed. Using the schedule for this test is the model's reading.
    - Work after the new claim is filed: count it. The work need not fall in
      the earlier benefit year, and benefits "will not be paid" from the new
      claim's effective date "until the week the claimant provides proof"
      (R994-403-104g(2)). So if the proof comes after filing, count in
      weeks_unemployed only the weeks from the week of proof on, the unpaid
      waiting week included, because a waiting week must be one for which the
      claimant "was eligible for benefits" (§ 35A-4-403(1)(d)(iii)). Counting
      the week of proof itself is the model's reading. Whether wage records
      that the state already holds are proof is not settled.
    - A claim that fails the test still starts a benefit year, as the model
      reads R994-403-102a(1). It lasts 52 weeks, and the claimant cannot file
      another regular Utah claim in that time unless this one is canceled. Keep
      describing the same claim.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own, but a claim has one waiting week and one maximum
    benefit.
    - For a claim that began last year, enter its start day, as explained under
      the amounts fixed when a claim takes effect, and what it was paid before
      January 1 in unemployment_insurance_benefits_already_paid. The model takes
      that off the maximum benefit, and charges no second waiting week if it is
      above zero.
    - If no amount is entered, the model uses its own benefit for last year, if
      that year has the claim's start day and weeks_unemployed. A week out of work
      for which the claim could be paid then also shows that the waiting week was
      served. Enter an earlier paid benefit year, and the pay since, for both
      years. If last year leaves it out, the model takes the claim to have met
      the test for a later benefit year then.
    - Someone who lived in another state last year needs the amount entered: the
      model works out Utah benefits only for a year with Utah as the state. So
      does a claim from 2014 in 2015, the first year that the model computes.
    - If neither is entered, the model charges a waiting week and gives the whole
      maximum benefit, which can be too little or too much. Zero as the amount
      paid doesn't show whether the waiting week was served. Then the model
      charges one, unless last year's weeks show it.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      describing the same earlier year, add covered pay earned since the entry
      was made, and do not mark the claim's own benefit year as an earlier one.
    - Enter ut_ui_high_quarter_wages and ut_ui_base_period_wages again for the
      new year. Unlike the claim history, they grow with incomes when carried
      over, which can raise the weekly benefit amount, and with it this test,
      and change the base-period tests. ut_ui_quarters_with_wages keeps the
      last number entered.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and ut_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.
    - For a different claim, enter that claim's own history. The benefit year
      of the claim described before it is now the earlier one: mark it as paid
      if it paid benefits, and set the input to false if it paid nothing. If
      that claim was canceled, describe the benefit year before it instead, if
      any. Enter every history input again, with false or zero for one that
      does not apply: each keeps the last value entered.
    - A claim filed in January before the year's first Sunday normally takes
      effect in December. Describe one filed on January 1 or 2, 2027 as a 2026
      claim, with a regular base period that ends June 30, 2026, or an
      alternate one that ends September 30, 2026.

    Amounts fixed when a claim takes effect. The maximum and the monetary
    requirement belong to the year the claim takes effect. For a claim that
    began last year, enter unemployment_insurance_benefit_year_start_day as a
    negative number of days before January 1. For example, a claim from November
    2, 2025 has day -60 in 2026: it keeps 2025's maximum of $777 and requirement
    of $5,300. A start day doesn't carry over, so enter it for each year. Without
    one the model takes the claim to begin in the simulated year. Then a claim
    from 2025, in 2026, can get up to $29 a week too much, or be refused for
    wages from $5,300 up to $5,500.

    Maximum weekly benefit: the DWS FAQ says claimants receive up to $801 for
    new claims effective on or after January 1, 2026, while the dated January
    2026 benefit schedule and the US DOL July 2026 compilation give $806. The
    statute's 62.5% cap, computed from the insured average fiscal year wage
    behind DWS's own published 2026 figures (the $5,500 monetary requirement
    and the $50,700 taxable wage base), is $806 or $807, never $801. The model
    uses $806.

    Benefit schedule: 28 rows of the January 2026 schedule print a weekly
    benefit $1 above 1/26 minus $5. The formula follows the statute for
    high-quarter wages of $20,332.00 through $21,059.99.

    Not modeled: automatic choice between the regular and alternate base
    periods; the workers' compensation extended base period (§ 35A-4-404);
    non-monetary eligibility; disqualifications; pension (§ 35A-4-401(2)(c)),
    severance and workers' compensation offsets; emergency and
    approved-training waiting-week waivers (§§ 35A-4-403(2)(b), 35A-4-403.5);
    weeks with varying earnings; liable-state and combined-wage claims;
    Extended Benefits and training extensions; work sharing; and child-support
    and income-tax withholding from payments, which do not change the benefit.
    Utah has no dependents' allowance or unemployment-rate duration schedule.
    The annual insured-wage computation behind the maximum is represented by
    the published amounts.

    Microsimulation limitation: claim-specific wage, quarter, earnings, weeks
    and claim-history inputs default to zero or false and are not imputed, so
    this program is inert in dataset runs unless users supply them.
    """

    value_type = float
    entity = Person
    label = "Utah Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ut_ui_monetarily_eligible"
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S403_2014040320140513.html",
        "https://web.archive.org/web/20260701215305/https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://jobs.utah.gov/ui/FAQ.html",
        "https://jobs.utah.gov/ui/jobseeker/claimantguide.pdf#page=8",
        # The maximum for benefit years that began in 2025
        "https://web.archive.org/web/20251121144014/https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=2",
        # The test for a later benefit year, and when a claim takes effect:
        # R994-403-101a, -102a and -104g
        "https://adminrules.utah.gov/Rule/2243/51/8245/R994-403",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-403-104g",
        # §§ 35A-4-201, -106, -205, -207 and -208
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S201_1800010118000101.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/35A-4-S106.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/35A-4-S205.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S207_2025050720250507.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/35A-4-S208.html",
        # R994-106, R994-201, R994-208 and R994-401-201
        "https://adminrules.utah.gov/Rule/2219/51/4475/R994",
        "https://adminrules.utah.gov/Rule/2224/51/4902/R994",
        "https://adminrules.utah.gov/Rule/2229/51/4916/R994",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-201",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        weekly_payable = person("ut_ui_weekly_payable", period)
        # The maximum is a total for the benefit year, so what the claim was paid before
        # this year comes off it.
        maximum_benefit_amount = person("ut_ui_maximum_benefit_amount", period)
        already_paid = person("ut_ui_benefits_already_paid", period)
        left_to_pay = max_(maximum_benefit_amount - already_paid, 0)
        weeks_unemployed = person("weeks_unemployed", period)
        waiting_weeks = person("ut_ui_waiting_weeks", period)
        weeks_paid = max_(weeks_unemployed - waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, left_to_pay)
