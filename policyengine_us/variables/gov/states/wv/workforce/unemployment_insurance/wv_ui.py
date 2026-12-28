from policyengine_us.model_api import *


class wv_ui(Variable):
    documentation = """
    Annual West Virginia Unemployment Insurance benefit.

    Implements the monetary test on the base period or alternative base period
    (W. Va. Code §§ 21A-6-1(5) and 21A-1A-5), the test for a later benefit year
    (§ 21A-6-1b), the benefit table weekly rate (§ 21A-6-10), the maximum
    benefit of 26 times the weekly rate (§§ 21A-6-10(b) and 21A-6-13), the
    unpaid one-week waiting period (§§ 21A-6-1(4) and 21A-6-2), the partial
    benefit reduction (§ 21A-6-11), the $61 minimum and weekly rate plus $60
    limit for a claimant not separated from employment (§ 21A-1A-27(2)), the
    odd-job and bonus path for a separated claimant (§ 21A-6-10 post-table
    (b)), partial payments after 26 weeks until the balance is exhausted
    (post-table (c)) and, from July 1, 2024, the accepted part-time employment
    rule (§ 21A-6-1d(g)).

    Each set of inputs describes one claim whose benefit year the simulated
    calendar year covers. weeks_unemployed counts weeks of total or partial
    unemployment as § 21A-1A-27 defines them, including weeks that § 21A-6-10
    post-table (b) (odd jobs, non-payrolled jobs and non-covered work) or
    § 21A-6-1d(g) (accepted part-time employment) pays. Weekly earnings are the
    same in every such week, and the claim starts from the full maximum benefit
    amount.

    Work out which base period applies: the wage and quarter inputs describe
    the regular base period, or the alternative base period of §§ 21A-1A-5(b)
    and 21A-6-1(5) when the claimant is not eligible under the regular one. The
    model does not compare the two periods.

    Later benefit years. A claimant who files for a later benefit year "must
    have returned to work and earned wages in covered employment after the
    beginning of his previous benefit year equal to or exceeding an amount
    eight times his weekly benefit rate amount established for the previous
    benefit year" (§ 21A-6-1b). One who falls short gets no benefits. Failing
    this test does not change wv_ui_weekly_benefit_amount or
    wv_ui_maximum_benefit_amount.
    Enter that history in unemployment_insurance_has_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. Where those inputs' own notes
    differ from these, follow these for West Virginia.
    - Which earlier year: the latest one set up under West Virginia's law
      before this claim, however long ago. That includes one on a combined-wage
      claim with West Virginia as the paying state (20 C.F.R. § 616.8(a)).
      Count it even if it paid nothing, and do not look past it to an older
      year that paid. The section doesn't mention payment. It says "his
      previous benefit year", which the model reads as the latest. An
      application that failed the base-period tests set up no year
      (§ 21A-1A-8).
    - Repaid benefits, and canceled claims: a year still counts if its benefits
      were repaid. Whether it counts if the claim was later canceled or found
      invalid is not settled; follow the agency's determination.
    - Another state's benefit year: leave it out. That is how the model reads
      § 21A-1A-8, under which a benefit year needs a claim filed under West
      Virginia's law.
    - Prior weekly benefit rate: the full rate for that year, before any
      deduction for earnings. If it was corrected, enter the one from the
      latest determination; the law does not settle that case, so this is the
      model's choice. The new claim's rate plays no part. A claimant with an
      earlier year whose prior rate is left at zero gets no benefits.
    - First day: count work from the Sunday that began that year. It is
      normally the Sunday of the week the claim was filed, or earlier if the
      agency granted a request to backdate the claim.
    - Wages to count: gross pay for covered work done since then. The section
      says "earned", so the model goes by when the work was done, not when it
      was paid. Include part-time work while drawing benefits, commissions,
      bonuses, and tips of at least $20 a month that must be reported to the
      employer (§ 21A-1A-28(a)). Include this pay whether or not it falls in
      the new base period.
    - A part-time job that never stopped: the law says "returned to work" and
      does not settle whether such a job counts. The agency's poster asks only
      for the earnings. The model's choice is to count the pay.
    - Work to leave out: self-employment, a partner's work for the partnership
      and other work that § 21A-1A-17 excludes, such as work for a church, some
      family, farm and household work, and most insurance or investment sales
      paid only by commission. The section's closing words bring back work,
      other than farm and household work, that is subject to the federal
      unemployment tax or that the state must cover for employers to get full
      credit against that tax.
    - Pay to leave out: pay for work done before that Sunday, even if paid
      later, including that part of a bonus; and vacation pay, severance pay or
      savings plans "earned prior to becoming totally or partially unemployed"
      (§ 21A-1A-28(b)(10)). That rule does not treat an employee as unemployed
      while on a vacation that the employees or their agent asked for at a set
      time and the employer granted, one the employer asked for with at least
      90 days' notice, or one the employer asked for on top of the regular
      vacation and paid at the regular daily rate or more. The model reads that
      as counting pay for those vacations.
    - Other payments that § 21A-1A-28 says are not wages: noncash pay for farm
      or household work, or for work outside the employer's trade or business;
      state National Guard pay, except on temporary duty that the Governor
      calls under §§ 15-1D-1 and 15-1D-2; retirement pay; employer-plan
      payments under a workers' compensation law, for medical or hospital
      costs of sickness or accident disability, or for death; sickness,
      disability or medical payments made more than six calendar months after
      the last month worked; payments to or from a § 401(a) trust or § 403(a)
      annuity plan, unless they pay a trust employee for services; tax under
      section 3101 of the Internal Revenue Code that the employer pays, for
      farm work or work in a private home; payments, other than vacation or
      sick pay, made after the month the person turns 65 for a period in which
      the person did not work for the employer; and payments by a former
      employer for military training or service that no contract of hire
      requires.
    - More than $9,500 from one employer in a calendar year: not settled.
      Section 21A-1A-28(b)(1) takes pay above that limit out of "wages", with
      two exceptions. The excess counts where it is subject to a federal tax
      against which credit may be taken for state unemployment contributions.
      It also counts for four listed sections, and § 21A-6-1b is not one of
      them. So, word for word, the excess is left out here unless that federal
      tax applies to it. The agency's poster gives no limit, and we found no
      authority that applies one. The model's choice is to count all of the
      pay.
    - Also not settled: back pay, pay in lieu of notice, and paid leave in a
      job that continues, other than the three kinds of vacation above. The
      model counts whatever is entered.
    - Work covered only by another state's law: not settled. The law does not
      define "covered employment", and § 21A-1A-16 defines "employment" by its
      ties to West Virginia. But § 21A-2-6a lets the agency arrange with other
      states to treat their wages as insured here. A combined-wage claim
      transfers base-period wages only (20 C.F.R. § 616.8(a)). The model counts
      whatever is entered.
    - Federal civilian and military work: leave it out on an ordinary claim
      (§ 21A-1A-17(1)). On a claim based on federal service, count the service
      assigned to West Virginia; that is how the model reads 5 U.S.C.
      § 8502(b). For military service that qualifies under 5 U.S.C.
      § 8521(a)(1), enter the pay and allowances in the federal schedule that
      § 8521(a)(2) describes, not actual pay or basic pay alone. Use the pay
      grade at the latest discharge or release, and the schedule that applied
      when the first claim for the new benefit year was filed.
    - Work after the new claim is filed: the section sets no last day. It asks
      what the claimant has already earned, so the model's choice is to count
      wages up to the day of filing. Whether later work can make that claim
      payable, and when the claimant can file again, are not settled.
    - A claim that fails the test: whether it still starts a benefit year is
      not settled. If the claimant files again, describe the later claim. Mark
      the failed one as an earlier year only if the agency's determination says
      that it set one up. Otherwise keep the same earlier year.

    Claims that continue past January 1, and later claims. A benefit year runs
    52 or 53 weeks from the week the claim is effective (§ 21A-1A-8), so it
    often spans two calendar years. Each calendar year is worked out on its
    own: no remaining balance, prior payments or waiting week served before
    January 1 carries into it. The model charges a new waiting week and gives a
    new maximum benefit in each one, whatever the claim has already used. A
    claim crossing January 1 can therefore be paid less (a second waiting week)
    or more (a second maximum) across its benefit year than §§ 21A-6-1(4) and
    21A-6-13 allow.
    - The claim history does carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a continuing claim,
      keep the history it was filed with, and do not mark the claim's own
      benefit year as an earlier one.
    - Enter wv_ui_base_period_wages again for the new year. Left out, it grows
      with incomes, which can change the weekly benefit amount. The model reads
      the new year's benefit table, whose rates have not changed since 2024.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and wv_ui_gross_weekly_earnings,
      wv_ui_weekly_bonus_payable, wv_ui_weekly_bonus_paid,
      wv_ui_accepted_part_time_wages and wv_ui_accepted_part_time_bonus_paid.
      These five grow with incomes when carried over, so enter them even if
      they have not changed.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false,
      and the earlier value is lost. That includes the claim history. So enter
      that input for all of them.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. If that claim failed the test, follow the
      item above on a claim that fails. Enter every history input again, with
      false or zero for one that does not apply: each keeps the last value
      entered. Set the history inputs to false and zero only if no West
      Virginia benefit year came before.
    - When a benefit year ends during total unemployment, § 21A-6-2 requires a
      new waiting week before the new year's benefits. A run of the later claim
      charges it. The model cannot run the old and the new benefit year's weeks
      together in one calendar year.

    Parameters are read on January 1 of the simulated year, and mid-year
    changes keep their true effective dates, so a YEAR run applies them from
    the next year. The SB 841 benefit table and the accepted part-time
    employment rule, both effective July 1, 2024, apply from 2025. A 2024 run
    uses WorkForce West Virginia's May 2023 benefit table (Rev. 5.23), dated
    January 1, 2024 because it prints no effective date. It matches, row for
    row, the encoded July 2024 table, which follows the agency tables in three
    SB 841 rows that the act prints differently (the notes in rate_table.yaml
    list them). The rate table starts in 2024, so the model covers 2024 onward;
    the eligibility, waiting-week and maximum-benefit parameters carry their
    historical start dates.

    Not modeled: extended base periods; § 21A-6-12 suspension of partial
    benefits while the fund is under $5 million; § 21A-6-1a seasonal workers;
    non-monetary eligibility (§ 21A-6-1(1)-(3) and (6), the § 21A-6-1d work
    search and referral rules); § 21A-6-3 disqualifications; offsets for
    pensions, wages in lieu of notice, vacation pay, workers' compensation and
    benefits from other states; interstate claims, in which West Virginia is
    the liable state for a claimant who lives in another state (the model pays
    only members of West Virginia households); Extended Benefits (§ 21A-6A),
    emergency (COVID-era) programs and waivers, and training extensions;
    short-time compensation (§ 21A-6B); and agency tables in force before 2024.

    Microsimulation limitation: the wage and quarter inputs (base period wages,
    quarters with wages and weekly earnings) default to 0, the claim-history
    inputs default to false and 0, and none is imputed in the national dataset.
    So the program is inert in dataset runs and pays benefits only when those
    inputs are supplied through the household calculator.
    """

    value_type = float
    entity = Person
    label = "West Virginia unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "wv_ui_monetarily_eligible"
    reference = (
        # PDF pages 6 (§21A-6-1), 9 (§21A-6-1d(g)), 10 (§21A-6-10) and 27
        # (§21A-6-10 post-table (b), (c) and (g), effective July 1, 2024)
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=6",
        "https://code.wvlegislature.gov/21A-6-2/",
        "https://code.wvlegislature.gov/21A-6-13/",
        "https://code.wvlegislature.gov/21A-1A-5/",
        "https://code.wvlegislature.gov/21A-1A-8/",
        "https://code.wvlegislature.gov/21A-1A-27/",
        "https://code.wvlegislature.gov/21A-6-11/",
        # The test for a later benefit year
        "https://code.wvlegislature.gov/21A-6-1B/",
        "https://workforcewv.org/wp-content/uploads/2025/09/UC-Benefit-Rate-Poster-for-Website-Updated-7.25.pdf#page=1",
        # Backdating
        "https://workforcewv.org/wp-content/uploads/2026/01/Benefit-Rights-Information-12.25.pdf#page=1",
        # Wages and covered work
        "https://code.wvlegislature.gov/21A-1A-16/",
        "https://code.wvlegislature.gov/21A-1A-17/",
        "https://code.wvlegislature.gov/21A-1A-28/",
        "https://code.wvlegislature.gov/21A-2-6A/",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wv.workforce.unemployment_insurance
        weekly_payable = person("wv_ui_weekly_payable", period)
        maximum_benefit_amount = person("wv_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # The one-week waiting period is unpaid (§21A-6-1(4), §21A-6-2).
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        # Only the dollar total is capped: §21A-6-10 post-table (c) lets a
        # claimant drawing partial benefits keep receiving payments after 26
        # weeks "until the maximum benefit balance is exhausted", so paid
        # weeks are not capped. The weekly payable amount is assumed the same
        # in every paid week, and each year starts from a full maximum.
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
