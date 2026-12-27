from policyengine_us.model_api import *


class ky_ui(Variable):
    documentation = """
    Annual Kentucky regular unemployment insurance benefit.

    Waiting week and maximum. KRS 341.380(4) caps the dollar amount, rather
    than weeks paid. KRS 341.350(2) makes the first week an unpaid waiting week
    that becomes compensable once the remaining balance on the claim is no more
    than that week's amount, so only a claim drawn down to the maximum benefit
    amount receives it. The agency's claimant guide (PAM-400, pages 22 and 49)
    leaves out that exhaustion rule; the model follows the statute.

    Later benefit years. "An otherwise eligible worker under this chapter shall
    be ineligible for benefits for any week in a benefit year unless,
    subsequent to the beginning of the worker's immediately preceding benefit
    year, he or she returned to work and earned wages in covered employment
    equal to at least five (5) times his or her weekly benefit rate established
    for the previous benefit year" (KRS 341.355). A claimant who falls short
    gets no benefits, but failing this test does not change
    ky_ui_weekly_benefit_amount, ky_ui_weekly_payable or
    ky_ui_maximum_benefit_amount. Enter that history in
    unemployment_insurance_has_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. Where those inputs' own notes
    differ from these, follow these for Kentucky.
    - Which earlier year: the latest one set up under Kentucky's law before
      this claim, on a combined-wage claim too (20 C.F.R. § 616.8(a)). Count it
      even if it paid nothing. A benefit year needs only a request and the
      base-period wage tests, "without regard to any other provision of this
      chapter" (KRS 341.090(3)), so a claim refused under this test set one up
      too. That is the model's reading; we found no agency page that confirms
      it. An application that failed the base-period tests set up no year. The
      model treats a claim that the state canceled the same way. The claimant
      guide (page 35) allows canceling only for a claimant who also qualifies
      in another state and wants that state's benefits before receiving any
      from Kentucky. If a claimant just stopped claiming, count the year.
    - The law does not settle whether a year that ended long ago is still the
      "immediately preceding" one. The model's choice is to count it. Leaving
      out a year under another state's law is also the model's choice.
    - Prior weekly benefit rate: the full rate on the latest determination for
      that year, before any deduction for earnings. If the state corrected it
      later, enter the corrected rate; the law does not settle that case, so
      this is the model's choice. The new claim's rate plays no part. A
      claimant with an earlier year whose prior rate is left at zero gets no
      benefits.
    - First day: count work from the Sunday that began that year. It is
      normally the Sunday of the week the claim was filed (787 KAR 1:090
      § 2(3)). If the state backdated the claim for good cause, it is the
      Sunday of the week in which the worker became unemployed, or of the
      second calendar week before the filing date, whichever is later
      (§ 2(4)). If the employer filed the claim, it is the Sunday of the week
      in which the unemployment began (§ 4(2)).
    - Wages to count: gross pay for work done since then in jobs that
      Kentucky's unemployment insurance law covers, even if not yet received.
      Include part-time work while drawing benefits, commissions, bonuses, and
      tips reported to the employer in writing (KRS 341.030(1) and (3)). Do not
      stop at the taxable wage base.
    - A part-time job that never stopped: the law says "returned to work" and
      does not settle whether such a job counts. The model's choice is to count
      it.
    - Vacation and sick leave pay: count what work since then built up. The
      state Supreme Court has said that leave payments "do count as wages, in
      the quarter paid" (No. 2010-SC-000252-DG, note 1). It said so in passing,
      in a case about which quarters make up an injured worker's base period.
      Whether leave built up before that year began counts if paid later is
      not settled; the model counts whatever is entered.
    - Wages to leave out: pay for work done before that Sunday, even if paid
      later; self-employment income; state National Guard duty; and other work
      that KRS 341.055 excludes, such as work for a church, some family, farm
      and household work, and commission-only insurance sales, unless the
      employer elected coverage.
    - Payments that KRS 341.030 says are not wages: repaid expenses, up to the
      amount actually spent and accounted for; meals and lodging for the
      employer's convenience; noncash pay for farm or household work;
      employer-plan payments for retirement, under a workers' compensation law,
      for medical or hospital costs of sickness or accident disability, or for
      death, the last only if the worker cannot take cash instead, assign the
      benefit or cash it in; sickness, disability or medical payments made more
      than six calendar months after the last month worked; and the worker's
      Social Security tax or state unemployment payment, if the employer pays
      it without deducting it, for farm work or work in the employer's home.
    - Severance: the agency's employer guide (page 15) says it is not wages,
      and describes it as "paid at the discretion of the employer, and
      calculated with a formula based in part on the employee's length of
      service". Leave that kind out. The statute does not name severance, so
      other kinds are not settled.
    - Also not settled: pay in lieu of notice, which the claimant guide (page
      29) calls wages but KRS 341.390(2) sets apart from "wages earned"; and
      back pay, which KRS 341.415(1)(a) ties to the weeks it covers. The model
      counts whatever is entered.
    - Work covered only by another state's law: not settled. KRS 341.355 says
      "covered employment", and KRS 341.370(7) names other states' laws when it
      means them. But KRS 341.050(3) covers work subject to the federal
      unemployment tax, and KRS 341.145(3)(b) treats wages insured in another
      state as earned in covered employment, to carry out reciprocal
      arrangements between states. The model counts whatever is entered.
    - Federal civilian and military work: leave it out on an ordinary claim
      (KRS 341.055(5)-(6)). On a claim based on federal service, count the
      service assigned to Kentucky. That is how the model reads KRS
      341.145(3)(b) and 20 C.F.R. §§ 609.4(d) and 614.4(d). For military
      service, enter the pay and allowances in the federal schedule that 5
      U.S.C. § 8521(a)(2) describes, not actual pay or basic pay alone. Use the
      pay grade at the latest discharge or release, and the schedule that
      applied when the first claim for the new benefit year was filed.
    - Work after the new claim is filed: the law bars weeks "unless" the wages
      are earned and sets no last day, so the model's choice is to count it. If
      later work is what meets the test, count in weeks_unemployed only the
      weeks from then on, the unpaid waiting week included: that week must be
      one for which the claimant is eligible (KRS 341.350(2)). Whether earlier
      weeks become payable is not settled.
    - A claim that fails the test still starts a benefit year, as the model
      reads KRS 341.090(3). The claimant can resume that claim after earning
      enough, but cannot start another benefit year until it ends, after 52
      weeks, or 53 if two base periods would otherwise share a quarter.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges a new waiting week and gives a
    new maximum benefit in each one, whatever the claim has already used.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      describing the same earlier year, add covered pay earned since the entry
      was made, and do not mark the claim's own benefit year as an earlier one.
    - Enter ky_ui_high_quarter_wages, ky_ui_base_period_wages and
      ky_ui_last_two_quarters_wages again for the new year. Unlike the claim
      history, they grow with incomes when carried over, which can change the
      weekly benefit amount and the base-period tests.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and ky_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. The benefit year
      of the claim described before it is now the earlier one, even if it paid
      nothing. Enter every history input again, with false or zero for one
      that does not apply: each keeps the last value entered. Set the history
      inputs to false and zero only if no Kentucky benefit year came before.

    Maximum weekly benefit amount. The law fixes it when a benefit year begins
    (KRS 341.380(3)). Enter unemployment_insurance_benefit_year_start_day, the
    Sunday the benefit year begins, counting January 1 of the year being run
    as day 1. Leave it blank if the benefit year began in an earlier year. In
    2026, days from 186 (July 5) on use $746; earlier days use $720. A
    missing, zero or negative day uses January 1. A wrong maximum can also
    decide the test of wages in the last two quarters, which requires eight
    times the weekly benefit amount (KRS 341.350(6)). None of this affects the
    test for a later benefit year.
    - Benefit years begun from July 5, 2026 on, with the day left blank: the
      model uses $720 instead of $746 in 2026. With base-period wages of about
      $62,527 or more, it wrongly passes last-two-quarter wages of $5,760.00
      to $5,967.99.
    - Benefit years begun before July 5, 2026, for weeks in 2027: the model
      uses $746 instead of $720. With base-period wages of about $62,527 or
      more, it wrongly fails last-two-quarter wages of $5,760.00 to $5,967.99.
    - Benefit years begun before July 6, 2025, for weeks in 2026: the model
      uses $720 instead of $694. With base-period wages of about $60,346 or
      more, it wrongly fails last-two-quarter wages of $5,552.00 to $5,759.99.
    - Lower base-period wages, down to about $60,430 in the first two cases and
      $58,249 in the third, give a narrower range from the same lower end, to a
      cent below eight times the weekly amount that they give.

    Not modeled: the job-injury extended base period; non-monetary eligibility
    and disqualifications; pension, pay in lieu of notice (KRS 341.390(2)),
    workers' compensation, and other offsets; Extended Benefits,
    approved-training extensions, work sharing, and variable weekly earnings;
    the KRS 341.385(1) state-average-unemployment-rate schedule (weeks use the
    agency's published duration); and the biennial CPI-U adjustment of the
    $1,500 minimum base-period wages (KRS 341.350(6); the agency still
    publishes $1,500).

    Microsimulation limitation: the wage and claim-history inputs default to
    zero or false and are not imputed, so this program is inert in dataset
    runs.
    """

    value_type = float
    entity = Person
    label = "Kentucky Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ky_ui_monetarily_eligible"
    reference = (
        # KRS 341.350 and 341.380
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=56868#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=56868#page=2",
        "https://apps.legislature.ky.gov/LAW/STATUTES/statute.aspx?id=53243#page=1",
        "https://apps.legislature.ky.gov/LAW/STATUTES/statute.aspx?id=53243#page=2",
        # The test for a later benefit year: KRS 341.355 and 341.090
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=39674#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32243#page=1",
        # Wages and covered work: KRS 341.030, 341.050, 341.055 and 341.145
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=52055#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32235#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=51337#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=52443#page=1",
        # KRS 341.370, 341.385, 341.390 and 341.415
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=53246#page=2",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=54211#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32298#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=52454#page=1",
        # 787 KAR 1:090
        "https://apps.legislature.ky.gov/law/kar/titles/787/001/090/",
        # Claimant guide (PAM-400) and employer guide
        "https://kcc.ky.gov/career/individuals/Documents/PAM400.pdf#page=22",
        "https://kcc.ky.gov/career/individuals/Documents/PAM400.pdf#page=29",
        "https://kcc.ky.gov/career/individuals/Documents/PAM400.pdf#page=35",
        "https://kcc.ky.gov/career/individuals/Documents/PAM400.pdf#page=49",
        "https://kcc.ky.gov/career/resources/Documents/KY%20UI%20Employer%20Guide_2026.pdf#page=15",
        # No. 2010-SC-000252-DG
        "https://cases.justia.com/kentucky/supreme-court/2010-sc-000252-dg.pdf#page=2",
        # The $694 maximum before July 2025
        "https://oui.doleta.gov/unemploy/content/sigpros/2020-2029/January2025.pdf#page=2",
        "https://www.law.cornell.edu/cfr/text/20/609.4",
        "https://www.law.cornell.edu/cfr/text/20/614.4",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        weekly = person("ky_ui_weekly_payable", period)
        weeks = person("weeks_unemployed", period)
        maximum = person("ky_ui_maximum_benefit_amount", period)
        # KRS 341.380(4) caps the dollar amount, rather than weeks paid.
        # KRS 341.350(2) makes the first week an unpaid waiting week that
        # becomes compensable once the remaining balance on the claim is no
        # more than that week's amount, so only a claim drawn down to the
        # maximum benefit amount receives it. PAM-400 (pages 22 and 49) leaves
        # out that exhaustion rule; the model follows the statute.
        return where(
            weekly * weeks >= maximum,
            maximum,
            weekly * max_(weeks - 1, 0),
        )
