from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_continuing_claims import has_weeks_entered


class nj_ui(Variable):
    documentation = """
    Annual New Jersey regular Unemployment Insurance benefit under the
    Unemployment Compensation Law (N.J.S.A. 43:21-1 et seq.). It models
    monetary eligibility (§ 43:21-4(e)(4)), the test for a later benefit year
    (§ 43:21-4(e)(6)), the weekly benefit rate and dependency allowance
    (§ 43:21-3(c)), partial benefits (§ 43:21-3(b) and § 43:21-19(m)) and the
    maximum total benefits (§ 43:21-3(d)).

    No waiting week: § 43:21-4(d) says "The waiting period provided by this
    subsection shall not apply to benefit years commencing on or after January
    1, 2002", so no week in weeks_unemployed is deducted.

    Base year. nj_ui_base_period_wages and nj_ui_base_weeks describe the base
    year that applies to the claim. That is the regular one or, for a claimant
    who has too few base weeks and too little pay in it, one of the two
    alternative base years of § 43:21-19(c)(1): the last four completed
    calendar quarters, then the last three and the part of the current quarter
    before the benefit year begins. The rest of the calculation is the same for
    each. The caller works out which one applies, as nj_ui_base_period_wages
    explains; the model does not compare them.

    weeks_unemployed counts claimed weeks of unemployment as
    § 43:21-19(m)(1)(A) defines them: weeks without full-time work whose
    remuneration, counted after the disregard, is less than the weekly benefit
    rate. N.J.A.C. 12:17-2.1 also limits a week of partial unemployment to one
    with no more than 80 percent of the hours normally worked in the
    claimant's occupation; count only such weeks. The formula does not test
    hours. nj_ui_gross_weekly_earnings describes one representative week,
    applied to every claimed week.

    Section 43:21-3(d)(2) bars benefits "in excess of 26 times his weekly
    benefit rate in any benefit year", a dollar total rather than a count of
    payments, so a partial claimant keeps drawing reduced payments past 26
    weeks until the maximum benefit amount is paid or the 364-day benefit year
    (§ 43:21-19(d), 52 weeks) ends. NJDOL's employer FAQ describes a limit of
    26 weeks of benefits, and its calculator page a 365-day benefit year; the
    model follows the statute.

    Later benefit years. "The individual applying for benefits in any
    successive benefit year has earned at least six times his previous weekly
    benefit amount and has had four weeks of employment since the beginning of
    the immediately preceding benefit year" (§ 43:21-4(e)(6)). A claimant needs
    both parts, on top of the base-year test. One who falls short gets no
    benefits, though nj_ui_weekly_benefit_amount does not change. Enter that
    history in unemployment_insurance_has_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount,
    unemployment_insurance_insured_wages_since_prior_benefit_year and
    unemployment_insurance_insured_weeks_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. Where those inputs' own notes
    differ from these, follow these for New Jersey.
    - Which earlier year: the latest one set up under New Jersey's law before
      this claim, however long ago. That includes one on a combined-wage claim
      that New Jersey paid (20 C.F.R. § 616.8(a)). Count it even if it paid
      nothing, and do not look past it to an older year that paid: the law says
      "immediately preceding" and does not mention payment. An application that
      was not a valid claim set up no year (§ 43:21-19(d)).
    - Repaid benefits: the year still counts. If the agency later held the
      earlier claim invalid, the model reads § 43:21-19(d) to mean that there
      was no benefit year; follow the agency's determination.
    - Another state's benefit year: leave it out. That is how the model reads
      § 43:21-19(d), under which a benefit year needs a claim filed under New
      Jersey's law.
    - Previous amount: the full weekly benefit rate for that year, dependency
      benefits included, before any deduction for earnings. The model includes
      them because § 43:21-3(c)(2)(A) increases the rate itself. If the rate
      was corrected, enter the corrected one; the law does not settle that
      case, so this is the model's choice. The new claim's rate plays no part.
      A claimant with an earlier year whose previous rate is left at zero gets
      no benefits.
    - First day: count work from the Sunday that began that year, normally the
      Sunday of the week the claim was filed (N.J.A.C. 12:17-4.2(a)).
    - Weeks to count: calendar weeks, Sunday to Saturday, with covered work
      since then. They need not be in a row. The law sets no minimum pay or
      hours for them, so the model counts a week with little pay. Count a week
      once even if it held two jobs; the law does not settle that, so this is
      the model's choice. nj_ui_base_weeks is a different count.
    - Paid weeks without work: a 2019 appellate decision, unpublished and not
      binding, counted weeks when a school employer kept an employee on full
      pay but told the employee not to report (No. A-1154-17T3). The employee
      was "ready, willing and able" to work, only the employer prevented it,
      and payroll contributions were taken. Whether other paid weeks without
      work count is not settled.
    - Pay to count: gross pay for covered work done since that Sunday, even if
      paid later. The law says "earned", so the model goes by when the work was
      done. Include part-time work while drawing benefits, work for an earlier
      employer, and pay that is also in the new base year. Include commissions,
      bonuses and the cash value of noncash pay (§ 43:21-19(p)), tips reported
      to the employer in writing (§ 43:21-19(o) says how much counts if they
      were not), and sick pay during a job (N.J.A.C. 12:16-4.2).
    - Pay from covered jobs only: the law does not settle this for the six
      times. It says "earned", where § 43:21-5(a), on quitting, says "earned in
      employment". The agency's calculator page asks a claimant to have "earned
      six times your last claim's weekly benefit rate in covered employment",
      so the model's choice is to count covered pay only.
    - A job that never stopped: count its pay and weeks since that Sunday. The
      law does not ask for a new job.
    - Work to leave out, pay and weeks: work done before that Sunday, even if
      paid later; self-employment, meaning work that meets the three-part test
      of § 43:21-19(i)(6), not just work called contracting; and work that
      § 43:21-19(i) excludes on the conditions it gives, such as work for a
      church, some family, farm and household work, commission-only insurance,
      securities or real estate sales, and work relief. In 1994 an appellate
      court left out municipal workfare that was a condition of General
      Assistance, because § 43:21-19(i)(1)(D)(v) excludes work-relief programs
      (273 N.J. Super. 536). From July 22, 2026, P.L.2026, c.47 also excludes
      work as a temporary board worker for a district board of elections on an
      election day or in the early voting or mail-in ballot period, if the
      county board pays the worker no more than $1,000 in the calendar year.
      Whether such work before that date counts is not settled.
    - Pay to leave out: severance, which means pay "at termination under
      contract or obligation or by custom which is based on past services", and
      the weeks it covers (N.J.A.C. 12:17-8.7); residuals (N.J.A.C. 12:17-8.9);
      and what N.J.A.C. 12:16-4.2 says is not wages: sick leave paid after the
      job ended, a public employer's sick leave injury pay, workers'
      compensation, and disability or family leave benefits from the state plan
      or, with some exceptions, an approved private plan. Section 43:21-19(o)
      and (p) themselves list no excluded pay.
    - Salary that an employer keeps paying until an agreed end date is not
      severance. It "may be used to establish a claim for benefits after the
      period" it covers (N.J.A.C. 12:17-8.8), which the model reads to include
      this test.
    - Not settled: pay in lieu of notice, unused vacation paid when a job ends,
      and back pay, with the weeks each covers. On employer contributions,
      N.J.A.C. 12:16-4.7(a) counts back pay if the discharge was held invalid
      and the job was ordered restored, but not damages without the job. The
      model counts whatever is entered.
    - Work covered only by another state's law: leave it out on an ordinary
      claim. That is how the model reads § 43:21-19(i)(2)-(4). A combined-wage
      claim transfers base-year wages (20 C.F.R. § 616.8(a)); whether later
      work in another state counts there is not settled. The model counts
      whatever is entered.
    - Federal civilian and military work: on a claim based on federal service,
      count the service assigned to New Jersey. That is how the model reads
      5 U.S.C. §§ 8502(b) and 8521(b). On an ordinary claim the law does not
      settle it; leaving it out is the model's choice, because
      § 43:21-19(i)(7)(F) excludes it from employment and § 43:21-5(a) names it
      where it is to count. For military service, enter the pay and allowances
      in the federal schedule that 5 U.S.C. § 8521(a)(2) describes, not actual
      pay or basic pay alone. Use the pay grade at the latest discharge or
      release, and the schedule that applied when the first claim for the new
      benefit year was filed.
    - Work after the new claim is filed does not count: a claim is valid only
      if the claimant "has fulfilled" these conditions (§ 43:21-19(d)). Whether
      work in the filing week, before the claim was filed, counts is not
      settled; the model's choice is to count it.
    - A claim that fails the test sets up no benefit year (§ 43:21-19(d)). The
      claimant can file again after meeting both parts. Then describe the later
      claim, with the base year measured from its own date, and keep the same
      earlier year.

    Claims that continue past January 1, and later claims. Each year's inputs
    describe one claim. For a continuing claim enter the number of days
    before January 1 as a negative unemployment_insurance_benefit_year_start_day.
    Enter actual unemployment_insurance_benefits_already_paid for this claim
    before January 1, including zero if nothing was paid. A blank or -1 uses
    last year's nj_ui only when the starts and weeks match this claim.
    Count full weeks from Sunday at last year's weekly payment as the limit.
    After a full week, use a positive reported total in full if last year's
    base weeks, wages and weekly payment are all zero.
    Without a match nothing is deducted. In each year count only weeks on
    this claim ending that year. For partial work enter each year's gross
    weekly earnings, including zero when work stops. Enter actual payments
    if a representative week would misstate the total.
    - The claim history does carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a continuing claim,
      keep the history it was filed with, and do not mark the claim's own
      benefit year as an earlier one.
    - Leave nj_ui_base_period_wages out for the new year, for everyone, or enter
      the same amount for all. With the claim's start day entered, the model
      keeps last year's. Without it the amount grows with incomes, as for a new
      claim. nj_ui_base_weeks and nj_ui_dependent_count keep the last number
      entered; for a continuing claim, leave them as they are.
    - Only weeks_unemployed entered for this year count toward this year's
      payment. Also enter nj_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. Enter every history input again, with
      false or zero for one that does not apply: each keeps the last value
      entered. Set the history inputs to false and zero only if no New Jersey
      benefit year came before.

    The weekly maximum follows the year the claim begins (N.J.A.C.
    12:15-1.2(a)). A 2013 claim keeps its $624 maximum in 2014, including
    dependency benefits. Earlier starts use a fallback maximum.
    A 2014 claim keeps its $145 base-week and $7,300 alternative earnings
    tests in 2015. Starts before 2014 use fallback earnings tests.

    P.L.2026, c.47, approved and effective July 22, 2026, changed the
    § 43:21-19(m)(2) exclusion of county board of elections pay mid-year; no
    parameter carries that rule, which callers apply through
    nj_ui_gross_weekly_earnings.

    Not modeled: automatic choice between the regular and alternative base
    years; the base years set by a disability in § 43:21-19(c)(2)-(3);
    qualifying on 770 hours of harvest work (§ 43:21-4(e)(5)(C)); non-monetary
    eligibility (able, available and actively seeking work), disqualifications
    and the corporate-officer exclusion; self-employment assistance allowances;
    pension, severance and workers' compensation offsets; the § 43:21-3(d)(2)
    limit of one and one-half times the maximum for a claimant who qualifies
    under both § 43:21-4(c) and (f) in one benefit year; varying earnings by
    claimed week; Extended Benefits, training extensions and work sharing; and
    interstate and combined-wage claims (the household's state stands in for
    the state paying the claim). New Jersey sets no minimum weekly benefit, so
    none is imposed.

    Microsim limitation: the wage, base-week, dependent and earnings inputs
    default to 0, the claim-history inputs default to false and 0, and none is
    imputed in the national dataset, so the program is inert in dataset runs
    and pays benefits only when those inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "New Jersey Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "nj_ui_monetarily_eligible"
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41225?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41232?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/index.shtml",
        # The regular and alternative base years: § 43:21-19(c)(1)
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=123",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=124",
        "https://www.nj.gov/labor/myunemployment/before/about/who/alternatebaseyears.shtml",
        # The test for a later benefit year: § 43:21-4(e)(6), then
        # § 43:21-3(c)(2)(A), § 43:21-5(a), and § 43:21-19(d), (i), (o) and (p)
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=18",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=11",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=25",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=125",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=127",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=137",
        "https://pub.njleg.gov/Bills/2026/PL26/47_.HTM",
        "https://nj.gov/labor/myunemployment/assets/pdfs/PR-94.pdf#page=29",
        # N.J.A.C. 12:17-4.2, 8.7, 8.8 and 8.9, and 12:16-4.2 and 4.7
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-17-4-2",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-17-8-7",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-17-8-8",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-17-8-9",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-16-4-2",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-16-4-7",
        # No. A-1154-17T3 and 273 N.J. Super. 536
        "https://www.njcourts.gov/system/files/court-opinions/2019/a1154-17.pdf#page=9",
        "https://hallapproved.com/nj/cases/appeals/1994/2009802/",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance
        weekly_payable = person("nj_ui_weekly_payable", period)
        maximum_benefit_amount = person("nj_ui_maximum_benefit_amount", period)
        # § 43:21-4(d): no waiting week for benefit years from January 1, 2002.
        # § 43:21-19(d): the 364-day benefit year holds at most 52 weeks.
        # Candidate: us-nj:ui-benefit-year-364-days
        start = person("unemployment_insurance_benefit_year_start_day", period)
        # A week straddling January 1 ends in this year.
        elapsed = -np.minimum(start.astype(np.int64), 0) // 7
        remaining = max_(p.duration.benefit_year_weeks - elapsed, 0)
        weeks = where(
            has_weeks_entered(person, period),
            min_(person("weeks_unemployed", period), remaining),
            0,
        )
        paid = person("nj_ui_benefits_already_paid", period)
        balance = max_(maximum_benefit_amount - paid, 0)
        # § 43:21-3(d)(2) limits the dollar total, not the count of weeks.
        # § 43:21-6(b)(1) lets the division reduce a determination "to avoid
        # payment of benefits for a number of weeks in excess of the maximum
        # specified in subsection (d) of R.S.43:21-3", which points back to
        # that dollar limit and adds no separate week count.
        # Candidate: us-nj:ui-maximum-benefits-26-weeks
        return min_(weekly_payable * weeks, balance)
