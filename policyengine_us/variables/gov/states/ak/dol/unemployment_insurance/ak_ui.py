from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ak.dol.unemployment_insurance.ak_ui_weekly_benefit_amount import (
    constant_step_amount,
    continued_claim,
    prior_schedule_date,
)
from policyengine_us.variables.gov.states.ak.dol.unemployment_insurance.ak_ui_dependent_allowance import (
    dependent_count,
)
from policyengine_us.variables.gov.states.ak.dol.unemployment_insurance.ak_ui_weekly_payable import (
    weekly_payment,
)


class ak_ui(Variable):
    documentation = """
    Annual Alaska regular Unemployment Insurance benefit.

    Later benefit years. "An individual may not receive benefits under this
    chapter in two successive benefit years unless (1) the individual has
    performed services, whether or not in "employment" as defined in AS
    23.20.525, after the beginning of the first benefit year; and (2) the
    individual has earned wages for those services equal to at least eight
    times the individual's weekly benefit amount, excluding an allowance for
    dependents" (AS 23.20.381(g)). Enter that history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_wages_since_prior_benefit_year. Wages entered in
    unemployment_insurance_insured_wages_since_prior_benefit_year count too:
    the model reads the larger of the two totals. The defaults describe a first
    claim. Where those inputs' own notes differ from these, follow these for
    Alaska.
    - Which earlier year: the most recent Alaska one before this claim. Mark
      unemployment_insurance_received_in_prior_benefit_year true if Alaska paid
      any part of any week of it, on a combined-wage claim too (20 C.F.R.
      § 616.8(a)). A year that paid nothing, or in which the claimant served
      only the unpaid waiting week, does not trigger the test. A year under
      another state's law does not count, because the rule covers benefits
      "under this chapter".
    - Not settled about that year, so these are the model's choices. If it paid
      nothing but an older year did, leave the input false: the model reads
      "successive" as next in order, and the unpaid year comes between. If it
      paid benefits but ended long ago, it still counts, because it is still
      the one before. If it paid benefits based on federal service, it counts.
      If its benefits were later repaid, it still counts, unless the state
      canceled the claim. Under 8 AAC 85.075(f) that takes a request within the
      benefit year, repayment of all benefits that cannot be charged to a new
      benefit year, and an end to any disqualification for quitting,
      misconduct, refusing work or misrepresentation.
    - Prior weekly benefit amount: "The benefit amount of the first benefit
      year will be used" (8 AAC 85.255(a)), so the new claim's amount plays no
      part. Enter the full amount, before any cut for earnings and without the
      dependent allowance. If the state corrected it, entering the corrected
      one is the model's choice. If you leave the prior
      amount at zero, the test uses the highest weekly maximum in force
      before this calendar year. Enter the actual amount if pay falls short. A
      claim that began last year then needs one more entry; see "Repeat claims
      from last year".
    - First day: count work from the Sunday that began that year, normally the
      Sunday of the week the claim was filed (AS 23.20.520(4); 8 AAC
      85.100(c)).
    - Pay to count: gross wages and commissions for any work done since then,
      in any state, whether or not unemployment insurance covers the job, and
      part-time work while drawing benefits. The rule says "earned", so the
      model counts pay for that work that has not been received yet.
    - Tips: AS 23.20.530(a) treats them as wages only to the extent they are
      reported to the employer. The state's manual counts unreported tips too,
      but for weekly claims. Whether they count here is not settled; the model
      counts whatever is entered.
    - Federal work: civilian and military service count. That is the model's
      reading; we found no Alaska source on it. For military service, enter the
      pay and allowances in the federal schedule that 5 U.S.C. § 8521(a)(2)
      describes, not actual pay or basic pay alone. Use the pay grade at the
      latest discharge or release, and the schedule that applied when the first
      claim for the new benefit year was filed. Federal law sets that amount
      for a claim based on the service; using it for this test is the model's
      choice.
    - Pay to leave out of both pay inputs, under 8 AAC 85.255(b) and (c):
      "bonuses, dismissal pay, vacation pay, back pay awards, terminal or
      accrued leave, or any other remuneration that is not payment for services
      performed after the beginning of the first benefit year"; interest
      income and earnings from capital; jury duty; self-employment; and the
      family work and other payments below.
    - The statute is wider. AS 23.20.530(a) says that wages include pay from
      "self-employment" and "bonuses, back pay". The state applies its
      regulation, and the model follows it. Its manual says that "earnings from
      self-employment do not serve to meet the requalification amount", and
      treats work as self-employment only if it is free of the direction and
      control of the person it is done for, outside that person's usual course
      or place of business, and part of the worker's own ongoing business.
    - Severance: leave it out, whether or not the employer had to pay it. The
      model reads the regulation's "dismissal pay" as covering severance, and
      the regulation makes no exception for pay that is owed. The statute
      is narrower here. Of dismissal pay, it takes out of wages only
      "dismissal payments that the employing unit is not legally required to
      make" (AS 23.20.530(b)(8)).
    - Family work to leave out (AS 23.20.526(a)(4)): work for the claimant's
      son, daughter or spouse; work for a parent or legal guardian, if the
      claimant was under 21, was a full-time student during eight of the last
      12 months and intends to be one again within the next four months; and
      work by a child under 18 for a mother or father.
    - Payments that are not wages (AS 23.20.530(b)): payments under an
      employer's plan for its workers generally, or a class of them, for
      retirement, sickness or accident disability, related medical or hospital
      costs, or death; other employer payments on account of retirement;
      sickness, disability or medical payments made more than six calendar
      months after the last month worked; payments to or from a qualifying
      annuity plan, or a tax-exempt 401(a) trust unless they pay someone for
      working for the trust; the worker's Social Security and Medicare tax, if
      the employer pays it without deducting it; noncash pay for work outside
      the employer's trade or business; payments, other than vacation or sick
      pay, made after the month the worker turns 65 for a period without work;
      plan payments that supplement unemployment benefits; living costs while
      working away from home, up to actual expenses; pay for inactive service
      in the Alaska National Guard or Naval Militia; cafeteria-plan payments
      that would not otherwise be wages; and educational assistance that the
      worker can reasonably expect to exclude from income under 26 U.S.C.
      § 127(b).
    - Not settled: a bonus, vacation pay or back pay award earned wholly by
      work since that year began. Leaving it out is the model's choice. Nor
      does the regulation name holiday or sick pay, or say whether a crew share
      from commercial fishing is wages or self-employment. The model counts
      whatever is entered.
    - Work after the new claim is filed: the law sets no last day, so counting
      it is the model's choice. If later work is what meets the test, count in
      weeks_unemployed only the weeks from then on, the unpaid waiting week
      included, because a week under a disqualification cannot serve as the
      waiting week (AS 23.20.520(22)).
    - A claim that fails the test gets no benefits, and the model shows a
      weekly benefit amount of zero, though Alaska may still set one. Whether
      the claim starts a benefit year is not settled. AS 23.20.520(4) and (18)
      start one once the base-period tests are met, and 8 AAC 85.010(a)(14)
      leaves this test to a separate, nonmonetary determination. But the manual
      says that a 1998 Tribunal decision (98 1519) denied "the establishment
      of the new claim", because the claimant's only later work was
      self-employment, which the regulation's wording rules out. The model
      takes the first reading, so keep describing the same claim until that
      year ends.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      describing the same earlier year, add pay earned since the entry was
      made, and do not mark the claim's own benefit year as an earlier one.
    - Leave ak_ui_base_period_wages and ak_ui_high_quarter_wages out for the new
      year, for everyone, or enter the same amounts for all. With the claim's
      start day entered, the model keeps those of the year it began. Without
      it they grow with incomes, as for a new claim. Also enter the new year's own weeks_unemployed, which
      otherwise keeps the last number entered, and ak_ui_gross_weekly_earnings,
      which grows with incomes when carried over, so enter it even if it has
      not changed. ak_ui_quarters_with_wages keeps the last count.
    - Enter unemployment_insurance_benefit_year_start_day and
      unemployment_insurance_benefits_already_paid each year. Neither carries
      over. For a claim from last year, enter a negative start day counting
      back from January 1. Sunday, December 27, 2026 is day -5 in 2027.
    - Enter payments including dependent allowances for weeks of this claim
      that ended before January 1. Count weeks in the year they end because
      they cannot be claimed before then (8 AAC 85.102(g)). A positive amount
      with a negative start day reduces the maximum by the amount paid.
    - A claim has one waiting week (AS 23.20.375(b) and 23.20.520(22)).
      For days -6 through -1 it ends this year, so the model deducts it and
      treats a missing payment as zero. For day -7 or earlier, a positive
      payment shows that the waiting week is over. Otherwise the model
      generally deducts a waiting week and uses a fresh maximum, subject
      to the exceptions below.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false,
      and the earlier value is lost. That includes the claim history and
      ak_ui_quarters_with_wages. So enter that input for all of them.
    - For a different claim, enter that claim's own history. If the claim
      described before it paid benefits, that claim's benefit year is now the
      earlier one. Enter every history input again, with false or zero for one
      that does not apply: each keeps the last value entered. Set the history
      inputs to false and zero only if no Alaska benefit year came before the
      claim or the most recent one paid nothing.

    - In weeks_unemployed, count only weeks that end within 52 weeks of the start
      day; later weeks belong to a new claim (AS 23.20.520(4); 8 AAC 85.100(f)).
      The model does not check this. The benefit year has 53 weeks if a new claim
      would otherwise share a quarter with this claim's base period.
    Repeat claims from last year. If the earlier weekly amount is missing,
    enter the benefits already paid, including zero if none. Without that
    entry the model pays nothing. A positive payment without a start day
    also prevents payment for these repeat claims. For day -7 or earlier
    with zero paid, the model assumes the waiting week was served last year
    if at least two weeks are entered. With just one week it pays nothing.

    Amounts for 2009 and 2027. Claims filed before January 1, 2009 or
    January 3, 2027 keep their original schedule in the transition year
    (Alaska Labor release 08-87 and HB 302). The model uses the prior
    weekly benefit, allowance and maximum for start days -6 through -1
    and earlier starts with positive payments or a repeat claim with no
    earlier amount entered. In 2027 only, days 1 and 2 also qualify.
    A blank or zero start day gets the new amounts.

    For other starts on day -7 or earlier with no payments entered, the
    waiting week and remaining balance are uncertain. Weekly amounts and
    the maximum use the new schedule. The annual estimate deducts a waiting
    week at those rates and cannot exceed the original maximum or the
    original payment after earnings for all weeks entered.

    The 2027 benefit table and dependent allowance take effect only if the U.S.
    Secretary of Labor approves them, or finds approval unnecessary, by July 1,
    2027 (HB 302, section 17). A search on December 22, 2026 found no published
    determination; the state has announced them for claims from January 3,
    2027.

    Not modeled: the choice among the standard, alternate (AS 23.20.520(3))
    and extended (AS 23.20.376(a)) base periods, since the wage inputs describe
    whichever applies, and the AS 23.20.376(b) limit on benefits from wages
    before the standard base period; non-monetary eligibility and
    disqualifications, other than the test for a later benefit year; pension,
    severance, and workers' compensation offsets; Extended Benefits, training
    extensions, work sharing; infirm adult dependents; independent checks of lawful custody
    or more than half of support; mid-year dependent changes, including a later application for the
    allowance, which the model pays for every payable week; the original
    amounts for undated claims filed before January 3, 2027; and
    the yearly increase in the maximum benefit after 2027 (HB 302, section 12).

    Qualifying children. Give each person a unique nonzero person_id and
    each child the parent_1_id and parent_2_id of their parents. An unmarried
    child under 18 counts for each named parent in the home, even on another
    return. Marriage is assessed for the child using marital units and
    filing roles. Filing alone or being claimed on a joint return does
    not show marriage. Filing a return entered as married filing separately
    does. The head and spouse count eligible dependents on
    their return. If the ids establish that neither filer is a parent
    and a parent lives in the home, the child does not count for the filers.

    A positive own_children_in_household total can also cover children on
    another return who have an unknown parent and do not name the claimant,
    when the household establishes how many qualify. Children already
    counted are part of that total. If a grown child could be meant, or a
    child in the home names only a parent who lives elsewhere, the estimate
    stays unchanged. Someone less than 12 years younger than the claimant
    and any older spouse is not taken for that grown child. A spouse on
    another return counts there only if the entries show the marriage, for
    example a marital unit of the two or filing_status SEPARATE on both
    returns. Without that, a stepchild's baby can be taken for the
    claimant's own child. A parent missing from both the
    links and the count can enter the qualifying total directly.

    For a grandchild, sibling or other relative on the return, enter only
    the qualifying children in ak_ui_qualifying_children, or 0 if none
    qualify. Such relatives need court-ordered guardianship to count as
    legal wards. Leave -1 to use the estimate. A nonnegative count
    replaces it before the three-child cap. An entered ak_ui_dependent_allowance
    replaces the weekly amount. Old claims keep $24 per child. For the
    annual limit with uncertain payments, only a positive allowance
    overrides that rate. Use a child count of 0 to specify none.

    Microsimulation limitation: wage, quarter, weekly-earnings, claimed-week
    and claim-history inputs default to zero or false and are not imputed, so
    this program is inert in dataset runs unless those inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Alaska Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#23.20.350",
        "https://www.akleg.gov/basis/statutes.asp#23.20.375",
        # The test for a later benefit year
        "https://www.akleg.gov/basis/statutes.asp#23.20.381",
        "https://www.law.cornell.edu/regulations/alaska/8-AAC-85.255",
        # Benefit years, waiting weeks, family work and wages
        "https://www.akleg.gov/basis/statutes.asp#23.20.520",
        "https://www.akleg.gov/basis/statutes.asp#23.20.526",
        "https://www.akleg.gov/basis/statutes.asp#23.20.530",
        "https://www.law.cornell.edu/regulations/alaska/8-AAC-85.010",
        "https://www.law.cornell.edu/regulations/alaska/8-AAC-85.075",
        "https://www.law.cornell.edu/regulations/alaska/8-AAC-85.100",
        "https://www.law.cornell.edu/regulations/alaska/8-AAC-85.102",
        # Benefit Policy Manual, Miscellaneous 60.05 C, 375.05 C and 375.5 A
        "https://labor.alaska.gov/unemployment/policy/Misc.html",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        # Extended base periods, HB 302 and the 2027 notice
        "https://www.akleg.gov/basis/statutes.asp#23.20.376",
        "https://www.akleg.gov/basis/Bill/Text/34?Hsid=HB0302Z",
        "https://labor.alaska.gov/unemployment/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.mba
        weekly = person("ak_ui_weekly_payable", period)
        continued = continued_claim(person, period)
        # Day -1 is December 31. A waiting week that ended by then is not taken off
        # again.
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        first_week_over = continued & (start_day + 7 <= 0)
        # What the claim has paid before this year is no longer available.
        already_paid = person("unemployment_insurance_benefits_already_paid", period)
        # No entry says whether the claimant was out of work in that first week. If
        # not, the waiting week is still to come. Paying a single week in full would
        # then end further from the law than paying nothing.
        claimed_weeks = person("weeks_unemployed", period)
        served = first_week_over & ((already_paid > 0) | (claimed_weeks >= 2))
        waiting_weeks = where(served, 0, p.waiting_weeks)
        weeks = max_(claimed_weeks - waiting_weeks, 0)
        maximum = person("ak_ui_maximum_benefit_amount", period)
        left = max_(maximum - where(continued, max_(already_paid, 0), 0), 0)
        annual = min_(weekly * weeks, left)
        prior_date = prior_schedule_date(period)
        if prior_date is None:
            return annual

        # Without payment history, keep the calendar-year estimate up to
        # both limits of the original claim, even if no waiting week remains.
        uncertain = (start_day <= -7) & ~continued
        prior = parameters(prior_date)
        schedule = prior.gov.states.ak.dol.unemployment_insurance
        wages = person("ak_ui_adjusted_base_period_wages", period)
        base = constant_step_amount(wages, prior)
        count = dependent_count(person, period, schedule.dependents)
        allowance = count * schedule.dependents.amount
        if has_input_for_period(person.simulation, "ak_ui_dependent_allowance", period):
            entered = person("ak_ui_dependent_allowance", period)
            # Core fills blanks with zero when another claimant enters an amount.
            allowance = where(entered > 0, entered, allowance)
        earnings = person("ak_ui_gross_weekly_earnings", period)
        payable = weekly_payment(base, allowance, earnings, schedule.partial)
        maximum_weeks = person("ak_ui_max_weeks", period)
        ceiling = min_(payable * claimed_weeks, (base + allowance) * maximum_weeks)
        return where(uncertain, min_(annual, ceiling), annual)
