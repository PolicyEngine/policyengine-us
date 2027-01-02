from policyengine_us.model_api import *


class ms_ui(Variable):
    documentation = """
    Annual Mississippi regular Unemployment Insurance benefit under the
    Mississippi Employment Security Law (Miss. Code Ann. Title 71, Ch. 5).
    Implements the § 71-5-511(e) monetary eligibility tests, the § 71-5-511(f)
    wage test for a later benefit year, the § 71-5-503 weekly benefit amount
    (1/26 of high-quarter wages, $30 minimum, $235 maximum), the
    § 71-5-505(1) partial benefit ($40 earnings disregard), the § 71-5-505(1)
    and § 71-5-511(d) unpaid one-week waiting period, and the § 71-5-507
    maximum benefit amount (lesser of 26 times the weekly benefit amount and
    one-third of base-period wages). Mississippi has no dependents' allowance
    and no unemployment-rate duration schedule.

    One claim per year: each set of inputs describes one claim whose benefit
    year (§ 71-5-11 B: from the first day of the week of the valid claim to
    the day before the same day of the same month in the next calendar year)
    the simulated calendar year covers. The claim starts from the full
    § 71-5-507 maximum benefit amount, with the weekly benefit amount fixed for
    the benefit year (§ 71-5-503). A balance, prior payments or a served
    waiting week carried across January 1 is not modeled: a claim that spans
    two calendar years is computed as if each year began a new benefit year,
    so year-by-year runs charge a second waiting week and can pay more than
    the § 71-5-507 total for one benefit year.

    Later benefit years. "No individual may receive benefits in a benefit year
    unless, subsequent to the beginning of the next preceding benefit year
    during which he received benefits, he performed service in "employment" as
    defined in Section 71-5-11, subsection I, and earned remuneration for such
    service in an amount equal to not less than eight (8) times his weekly
    benefit amount applicable to his next preceding benefit year"
    (§ 71-5-511(f)). Regulation 311.00 adds: "These wages must be in covered
    employment and must be earned after the effective date of the prior
    benefit year." A claimant who falls short gets no benefits. The claim
    still starts a benefit year, because § 71-5-11 B calls a claim valid once
    the § 71-5-511(e) wages have been paid, so failing this test does not
    change ms_ui_weekly_benefit_amount. Enter that history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The
    defaults describe a first claim. Where those inputs' own notes differ from
    these, follow these for Mississippi.
    - Which earlier year: the last Mississippi one that paid benefits. If the
      most recent year paid nothing but an older one did, look past it: mark
      unemployment_insurance_received_in_prior_benefit_year true, enter the
      older year's weekly benefit amount and count wages from its start. The
      law does not settle that case, so this is the model's choice. The
      statute counts work from the last year "during which he received
      benefits", but multiplies the amount for "his next preceding benefit
      year", and the regulation speaks only of "the second benefit year". A
      year that paid nothing, or in which the claimant served only the unpaid
      waiting week, does not trigger the test. Leaving out a year paid under
      another state's law is the model's reading of § 71-5-11 O, which defines
      benefits as payments "as provided in this chapter". Include a
      combined-wage claim that Mississippi paid, because the paying state
      applies its own law (20 C.F.R. § 616.8(a)). Whether a year counts if its
      benefits were later repaid is not settled.
    - Prior weekly benefit amount: the full amount set for that year, before
      any reduction for earnings. Section 71-5-503 keeps one amount for the
      whole benefit year. If the state later corrected it, as § 71-5-517
      allows for good cause, enter the corrected amount; no text applies that
      to this test, so this is the model's choice. If you leave the prior
      amount at zero, the test uses the highest weekly maximum in force
      before this calendar year. Enter the actual amount if pay falls short, or
      if the claim began last year and
      unemployment_insurance_benefit_year_start_day is negative. Such a claim
      gets nothing without it, because the claim may have used up its benefits.
    - Wages to count: pay for covered work done since that year began,
      part-time work while drawing benefits included. Include commissions,
      bonuses and the cash value of noncash pay for such work (§ 71-5-11
      R(1)), and tips reported to the employer (Regulation 601.14). The
      statute says "earned", so include pay for such work that is not yet
      paid. That year began on its claim's effective date, normally the Sunday
      of the week the claim was filed; the agency can set another date in the
      cases that Regulations 300.00 and 302.00 list.
    - A part-time job that never stopped: count its pay. The statute asks only
      for work since that year began. Regulation 311.00 asks that claimants
      "have returned to work", which could be read to need a break first; the
      model follows the statute.
    - Vacation and holiday pay: count it if later work earned it, and leave it
      out if work before that year began earned it. This is the model's
      choice. It draws on Regulation 322.00, a rule about deductions from
      weekly benefits, which says such pay flows "from services rendered".
    - Wages to leave out: pay for work done before that year began;
      self-employment income (§ 71-5-11 I(14) and Regulation 603.00); railroad
      pay, unless an agreement that I(15)(f) authorizes covers it; and pay for
      other work that § 71-5-11 I excludes, such as church work, work for a
      spouse, son or daughter, and farm or household work below its size
      tests.
    - Payments that are not wages: § 71-5-11 R(1) takes out (a) payments under
      an employer's plan for retirement, sickness or accident disability,
      related medical or hospital expenses, or death, the last only if the
      employee cannot take cash or the premiums instead, assign the benefit or
      cash it in; (b) "Dismissal payments which the employer is not legally
      required to make"; (c) the employee's share of social security and
      Medicare tax, if the employer pays it without deducting it; and (d)
      payments to a cafeteria plan that qualifies under section 125 of the
      Internal Revenue Code, covers only employees and only noncash benefits,
      and includes no deferred compensation. Leave them out too. Section
      71-5-511(f) says "remuneration", so this list reaches the test only
      through the word "wages" in Regulation 311.00. Final wages and
      commissions earned by work since that year began are not dismissal pay.
    - Work wholly in another state: leave it out, unless it was incidental to
      work in Mississippi or was done outside the United States for a
      Mississippi-based employer. That is Regulation 603.02(A)'s test of
      employment. The law does not settle this, so it is the model's choice:
      § 71-5-11 I(13) makes work employment if a federal unemployment tax is
      due on it, "notwithstanding any other provisions of this subsection",
      which read literally takes in most private jobs in other states. Whether
      wages transferred from another state on a combined-wage claim count is
      not settled either.
    - Federal civilian and military work: on an ordinary claim, leave it out,
      except work for federal bodies that Congress lets states tax. Section
      71-5-11 I(15)(e) excludes the rest from employment. Whether federal law
      still makes it count toward this test is not settled, so leaving it out
      is the model's choice. On a claim based on federal civilian or
      qualifying military service, count the federal service assigned to
      Mississippi as if Mississippi law covered it (5 U.S.C. §§ 8502(b) and
      8521). For military service, enter the pay and allowances in the federal
      schedule that § 8521(a)(2) describes, not actual pay or basic pay alone.
      Use the pay grade at the latest discharge or release, and the schedule
      that applied when the first claim for the new benefit year was filed.
      Whether federal work counts on a claim that rests on other wages too is
      not settled.
    - Not settled: back pay for time not worked, sick pay kept on the payroll,
      dismissal pay the employer must make, other pay in lieu of wages when no
      work was done, unreported tips, and noncash farm or household pay. The
      statute asks for pay for service performed, though § 71-5-11 R(1) or
      Regulation 601.18 treats some of these as wages. The model counts
      whatever is entered.
    - Work after the new claim is filed: neither the statute nor the
      regulation sets an end date, so count it. If later work is what meets
      the test, count in weeks_unemployed only the weeks from then on, the
      unpaid waiting week included: under § 71-5-511(d), a week for which the
      claimant is not eligible under § 71-5-511 cannot be the waiting week.
      Whether the earlier weeks become payable is not settled; leaving them
      out is the model's choice.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      add to the total any pay earned after the entry was made, and do not
      mark the claim's own benefit year as an earlier one. For a different
      claim, enter that claim's own history: if the claim entered before it
      paid benefits, that claim's benefit year is now the earlier one. Enter
      every history input again, with false or zero for one that does not
      apply: each keeps the last value entered. Set the history inputs to
      false and zero only if no earlier Mississippi year paid benefits.
    - Each calendar year is still worked out on its own. For a claim that
      continues past January 1, enter its start day as a negative number. The
      model then keeps last year's ms_ui_high_quarter_wages and
      ms_ui_base_period_wages, if the new year has no entry for them. Without
      that day they grow with incomes, as for a new claim. Enter
      ms_ui_gross_weekly_earnings again, which grows with incomes too, and the
      new year's own weeks_unemployed; otherwise it keeps the last number entered.
      Whatever the claim has already used, the model charges a new waiting
      week and gives a new maximum benefit amount. It also applies the new
      year's maximum weekly benefit amount, which has been $235 for benefit
      years beginning on or after July 1, 2009.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.
    - Repeal date: §§ 71-5-11 and 71-5-511 are set to be repealed on July 1,
      2027, unless the legislature extends them (S.B. 2810 of 2023, § 60). It
      has moved that date before. The model assumes that both continue.

    weeks_unemployed counts weeks of unemployment as § 71-5-11 Q defines
    them. Under Q(1), these are weeks with no services and no wages payable,
    and weeks of less than full-time work with wages payable below the weekly
    benefit amount plus $40 (the amount as adjusted in § 71-5-505). Leave out
    weeks of voluntary employer payments "in lieu of the worker's regular
    wages" (full wage replacement), which Q(1) excludes. Q(1) says individuals
    receiving voluntary payments "of less than their set full weekly wage",
    and individuals whose weekly hours vary, "resulting in inconsistent weekly
    wages", who receive voluntary payments "for partial wage substitution",
    "may be considered 'unemployed'" but "would be required to report the
    gross amount of the voluntary payments to be treated as wages"; count such
    a week only if it qualifies with those payments included in
    ms_ui_gross_weekly_earnings. S.B. 2124 (2021 Regular Session) § 1 added
    these voluntary-payment sentences, and R(1)'s sentence counting payments
    "in lieu of the employee's regular wages" as wages, effective July 1,
    2021; how earlier law treated such payments is not modeled. The earnings
    input describes one
    representative week of that unemployment, applied to every claimed week,
    so the waiting week and each paid week carry the same earnings; claims
    whose weeks have different earnings are not modeled. MDES Regulation
    313.00 would also count a full-time week with wages below that amount; the
    model follows the statute.

    Q(3)-(5) address official administrative leave. S.B. 2124 (2021 Regular
    Session) § 1 added them, and its § 6 made the act effective July 1, 2021,
    so they apply from that date. Under Q(3), "Unemployment shall not include
    administrative leave" for a week in which all of these hold: (a) the
    employer "has designated their employee as being on official
    administrative leave"; (b) the leave "is for a specified period of time";
    (c) "There is no apparent permanent job separation"; and (d) the employee
    "has received compensation equal to his or her standard compensation".
    Q(4) is a separate rule: an individual "on official administrative leave,
    as designated by the employer," who "does not receive full compensation in
    line with his or her standard hours or salary" "may be eligible for
    unemployment insurance benefits as partially unemployed for the wages they
    are missing". Q(4) does not carry Q(3)'s specified-period and
    no-separation conditions. Count a week that qualifies under Q(4) in
    weeks_unemployed and enter the leave pay in ms_ui_gross_weekly_earnings.
    Q(5): "Any individual on official administrative leave is required to
    report all compensation received."

    Parameters are read on January 1 of the simulated year. Each value is
    dated at its effective date where a source confirms one, or otherwise at
    an anchor date its file's comment explains; a change effective mid-year
    (such as the $235 maximum for benefit years beginning on or after July 1,
    2009) applies from the next year's run, so 2010 is the first full YEAR
    run.

    Not modeled: the alternate base period MDES describes in its Rapid
    Response guide and extended base periods (§ 71-5-11 A defines only the
    standard base period, and the model follows it); benefit-year boundaries
    within the calendar year (§ 71-5-11 B's anniversary rule, Regulation
    314.00's claim-week rule and the "52 consecutive weeks" in MDES's FAQ);
    the annual § 71-5-503 computation of 60% of the state average weekly wage
    (the $235 ceiling for benefit years beginning on or after July 1, 2009 is
    used, the maximum MDES publishes); non-monetary eligibility under
    § 71-5-511(a)-(c) (registration, reemployment services, able, available
    and actively seeking work); the § 71-5-505(2) waiver of the waiting week
    after a presidential major disaster declaration and other emergency
    (COVID-era) waivers; § 71-5-513 disqualifications; offsets, including the
    § 71-5-513 A(6) pension offset; the § 71-5-509 seasonal-worker rules;
    combined-wage claims; liable-state (interstate) claims, since the model
    computes Mississippi UI only for Mississippi residents and so misses a
    nonresident's claim against Mississippi (MDES Interstate Claims;
    Regulation 318.00) and applies Mississippi rules to a resident whose
    base-period wages were earned in another state; Extended Benefits, federal
    emergency programs, training extensions and work sharing.

    Microsim limitation: high-quarter wages, base-period wages and quarters
    with wages default to 0 and are not imputed in the national dataset, so
    the program is inert in dataset runs and produces nonzero benefits only
    when those inputs are supplied. Gross weekly earnings default to 0 and are
    not imputed either; left at 0, they mean no earnings in the weeks claimed.
    The claim-history inputs default to a first claim and are not imputed
    either.
    """

    value_type = float
    entity = Person
    label = "Mississippi Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ms_ui_monetarily_eligible"
    reference = (
        # PDF pages 9, 21-22, 84-86, 88
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=9",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/benefit-eligibility-requirements/",
        "https://mdes.ms.gov/unemployment-claims/claims-information/interstate-claims/",
        "https://mdes.ms.gov/unemployment-faqs/",
        "https://mdes.ms.gov/media/444391/rapidresponseresourcebook_web.pdf#page=23",
        # S.B. 2124 (2021 Regular Session), sections 1 and 6
        "https://billstatus.ls.state.ms.us/documents/2021/html/SB/2100-2199/SB2124SG.htm",
        # Later benefit years: S.B. 2810 (2023 Regular Session), sections 11
        # (§ 71-5-11), 40 (§ 71-5-511), 42 (§ 71-5-517) and 60 (repeal date)
        "https://billstatus.ls.state.ms.us/documents/2023/html/SB/2800-2899/SB2810SG.htm",
        # Regulations 300.00, 302.00, 311.00, 322.00, 601.14, 601.18, 603.00
        # and 603.02
        "https://www.sos.ms.gov/adminsearch/ACCode/00000185c.pdf#page=18",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000185c.pdf#page=24",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000185c.pdf#page=31",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000185c.pdf#page=40",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000185c.pdf#page=43",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000185c.pdf#page=44",
        # Combined-wage claims, and federal civilian and military service
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance
        weekly_payable = person("ms_ui_weekly_payable", period)
        maximum_benefit_amount = person("ms_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # § 71-5-505(1) and § 71-5-511(d): one unpaid waiting week.
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        # § 71-5-507 limits the dollar total, not the count of weeks: the
        # individual "shall be entitled during any benefit year to a total
        # amount of regular benefits equal to twenty-six (26) times his weekly
        # benefit amount or one-third ( ⅓ ) of his total wages for insured
        # work paid during his base period, whichever is the lesser." A
        # partial claimant keeps drawing reduced payments until that total is
        # used up.
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
