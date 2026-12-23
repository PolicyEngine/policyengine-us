from policyengine_us.model_api import *


class tn_ui(Variable):
    documentation = """
    Annual Tennessee regular Unemployment Insurance benefit.

    Waiting week. The one-week waiting period is paid retrospectively only
    after the claimant is certified for it and the three consecutive weeks that
    follow (Tenn. Code Ann. § 50-7-302(a)(1)(E)(ii)). The model treats the
    year's weeks unemployed as one consecutive certified spell: a spell of four
    or more weeks is paid in full, and a spell of one to three weeks forfeits
    the waiting week. It does not track payment timing. Weekly earnings are
    assumed constant throughout the spell.

    Maximum weeks. The administering agency's exact biannual unemployment rate
    determination dates and reference months are unverified; the two 2026
    calendar-half proxies both yield the confirmed 12-week tier.

    Later benefit years. "If the qualifying base period wages of the claimant's
    current benefit year include wages paid prior to the establishment of a
    previous benefit year, the claimant shall not be eligible for any benefits
    under this chapter unless the claimant has been paid wages for insured work
    performed after the establishment of the previous benefit year equal to at
    least five (5) times the claimant's weekly benefit amount in the claimant's
    preceding benefit year" (§ 50-7-302(b)(1)). A claimant who falls short gets
    no benefits, though failing this test does not change
    tn_ui_weekly_benefit_amount. Enter that history in
    unemployment_insurance_has_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. Where those inputs' own notes
    differ from these, follow these for Tennessee.
    - When to leave both prior-year inputs false: on a first claim, and when
      none of the new claim's base-period wages were paid before the earlier
      year began. The law sets no test then, and the model can't tell. This is
      always so when the base period starts after that year began. An older
      agency guide (page 6) leaves this condition out; the model follows the
      statute.
    - Which earlier year: the latest one set up under Tennessee's law before
      this claim, a combined-wage claim that Tennessee paid included
      (20 C.F.R. § 616.8(a)). Count it even if it paid nothing, or if its
      benefits were repaid: the law asks whether a year was established, not
      whether it paid.
    - Which not to mark: a year under the law of another state, the District
      of Columbia, Puerto Rico or the Virgin Islands, as the model reads
      § 50-7-217(a). Leaving out an application refused for too little
      base-period pay is the model's choice; whether one sets up a benefit year
      is not settled. If an earlier claim was later found invalid, which is not
      settled either, follow the agency's determination.
    - Prior weekly benefit amount: the full amount set for that year, before
      any deduction for earnings. If it was corrected, enter the latest; the
      law does not settle that case, so this is the model's choice. The new
      claim's amount plays no part. A claimant marked with an earlier year
      whose prior amount is left at zero gets no benefits.
    - First day: the Sunday that began that year. It is normally the Sunday of
      the week the claim was filed, or earlier if the agency accepted a late
      claim for good cause (Rule 0800-09-01-.05(2)(e) and (4)). Use it both to
      see whether base-period wages were paid before that year and to count
      work since. The law says "establishment", which could also mean the day
      of filing, so this is the model's choice.
    - Wages to count: gross pay for covered work done since that Sunday and
      paid by the day the new claim was filed, whether or not it is also in the
      new base period. Include part-time work while drawing benefits,
      commissions, bonuses, tips that the worker reported to the employer in
      writing or that the employer allocated, and the cash value of noncash pay
      (§ 50-7-213(a)). Do not stop at the taxable wage base. Seasonal pay that
      § 50-7-306(d)(1) leaves out of the base period still counts here, as the
      model reads that section.
    - A part-time job that never stopped: count its pay for work since that
      Sunday. The law asks for paid work, not for a break in work.
    - Work to leave out: self-employment; and work that § 50-7-207(c) excludes,
      on its conditions, such as work for a church, for a son, daughter or
      spouse, or by a child under 18 for a parent, some farm work, railroad
      work under the federal railroad unemployment law, National Guard duty,
      and insurance sales paid only by commission. Insured work is "employment
      covered by this chapter" (§ 50-7-219), so the model also leaves out work
      covered only by another state's law, unless its wages were transferred to
      Tennessee on a combined-wage claim. The law does not say this outright.
    - Pay to leave out: pay for work done before that Sunday, even if paid
      later. The law does not say how to split a bonus for work on both sides.
    - Payments that § 50-7-213(d) says are not wages: payments under an
      employer's plan or system for employees generally, or for a class of
      them, on account of retirement, sickness or accident disability awarded
      under a workers' compensation law, medical and hospital costs of sickness
      or accident disability, or death. Death payments are left out only if the
      worker can't take any part of the payment, the premium or the employer's
      contributions to the premium instead of the death benefit; has no right to
      assign the benefit; and has no right to cash in place of it on leaving the
      plan or the job, or when the plan or policy ends. Also not wages: payments
      that the employer makes to the worker, or on the worker's behalf, for
      sickness or accident disability, or for the medical or hospital costs of
      either, more than six calendar months after the last month worked for
      that employer; and the worker's Social Security and Medicare tax, if the
      employer pays it without deducting it. But § 50-7-213(b) always counts
      pay on which the employer owes the federal tax that state unemployment
      premiums are credited against.
    - Back pay: the law treats it as paid in the period it was awarded for
      (§ 50-7-303(e)(1)), so leave out what was awarded for time before that
      Sunday, and treat it as paid before that year when you check the base
      period. Whether back pay for later weeks without work counts is not
      settled; the model counts whatever is entered.
    - Severance and pay in lieu of notice: leave them out if the job ended
      before that Sunday. From a later job, whether they are pay for "work
      performed" is not settled. Nor is it settled for unused leave paid out
      at the end of a job, or for employer sick pay in the first six months.
      The model counts whatever is entered.
    - Federal civilian and military work: leave it out on an ordinary claim
      (§ 50-7-207(c)(1)). On a claim based on federal service, count the
      service assigned to Tennessee; that is how the model reads
      5 U.S.C. § 8502(b). For military service, enter the pay and allowances in
      the federal schedule that 5 U.S.C. § 8521(a)(2) describes, not actual pay
      or basic pay alone. Use the pay grade at the latest discharge or release,
      and the schedule that applied when the first claim for the new benefit
      year was filed.
    - Work after the new claim is filed: the law sets no last day, so stopping
      at the day of filing is the model's choice. Under § 50-7-217(c) a claim
      is valid if the claimant "has been paid the wages", which points to a new
      claim once they are paid. Describe that later claim, with its own base
      period, and count in weeks_unemployed only the weeks from then on. The
      older guide suggests instead that the first claim can become payable. If
      the agency does that, keep that claim's base period, add the later pay,
      and count only the weeks after the test is met.
    - A claim that fails this test: the model reads § 50-7-217(c) to say that
      it sets up no benefit year. For the next claim, keep the same earlier
      year, add covered pay since, and check again whether any wages in the new
      base period were paid before that year began.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model gives a new maximum benefit in each
    one, whatever the claim has already used, and treats its weeks as a new
    spell: a year with one to three weeks loses one of them, even if the claim
    has already served its waiting week.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history as filed, and do not mark the claim's own benefit year as an
      earlier one.
    - Enter tn_ui_high_quarter_wages, tn_ui_second_high_quarter_wages and
      tn_ui_base_period_wages again for the new year. Unlike the claim history,
      they grow with incomes when carried over, which can change the weekly
      benefit amount and the base-period tests.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and tn_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. Enter every history input again, with
      false or zero for one that does not apply: each keeps the last value
      entered. Set the history inputs to false and zero only if no Tennessee
      benefit year came before the claim, or if none of its base-period wages
      were paid before the latest one began.
    - The law fixes a claim's maximum weeks for its whole benefit year
      (§ 50-7-301(d)(4)(B)), but the model uses the simulated year's
      unemployment rate. It also reads that year's benefit table. Every rate in
      the model gives 12 weeks, and the table has not changed since December 1,
      2023, so no result is wrong for either reason today.

    Not modeled: alternate and extended base periods, other than the ones that
    the notes of tn_ui_base_period_wages say to enter; non-monetary
    eligibility, disqualifications, pension, severance and workers'
    compensation offsets, Extended Benefits, training extensions, work sharing,
    the National Guard remuneration exception, and combined-wage claims, except
    that transferred wages can be entered.

    Microsim limitation: the wage and claim-history inputs default to 0 or
    false and are not imputed in the national dataset, so the program is inert
    in dataset runs and produces nonzero benefits only when those inputs are
    supplied through the household calculator.
    """

    value_type = float
    entity = Person
    label = "Tennessee Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "tn_ui_monetarily_eligible"
    reference = (
        # PDF pages 285-292
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=285",
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2026/TNCodeBill_Volume2_2026.pdf#page=35",
        # § 50-7-302(b)(1), the test for a later benefit year
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2026/TNCodeBill_Volume2_2026.pdf#page=36",
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=295",
        # An older copy of the agency's guide, page 6
        "https://assets-global.website-files.com/5e397b924bc97216345bb768/6373ef42294b99c72aeb3b30_Tennessee%20State%20Unemployment%20Notices.pdf#page=6",
        # Benefit year, base period, covered work, wages, back pay, seasonal pay
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-217/",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-218/",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-219/",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-207/",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-213/",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-303/",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-306/",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-0800-09-01-.05",
        # Combined-wage claims and federal service
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula_2026(person, period, parameters):
        weekly_payable = person("tn_ui_weekly_payable", period)
        mba = person("tn_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # § 50-7-302(a)(1)(E)(ii) pays the waiting week only once the
        # claimant is certified for it and each of the three weeks after it,
        # so spells shorter than four weeks forfeit one week.
        # The indexed weeks set the full-WBA dollar balance, which partial
        # weeks exhaust more slowly.
        weeks_paid = where(
            weeks_unemployed >= 4,
            weeks_unemployed,
            max_(weeks_unemployed - 1, 0),
        )
        return min_(weekly_payable * weeks_paid, mba)
