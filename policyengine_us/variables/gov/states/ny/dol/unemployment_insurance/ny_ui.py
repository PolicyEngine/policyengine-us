from policyengine_us.model_api import *


class ny_ui(Variable):
    documentation = """
    Annual New York regular Unemployment Insurance benefit.

    Implements monetary eligibility (§ 527(1)(d)), the work requirement for a
    claimant with an earlier claim (§ 527(6)), the weekly benefit rate
    (§ 590(5)(a)), the partial benefit (§§ 522, 523, 525 and 590(5)(c)), the
    26-times-rate benefit-year dollar limit (§ 590(4)), and the unpaid
    effective-week waiting period (§ 590(7)). Section 590(4) says benefits
    "shall not be paid in an amount greater than twenty-six times" the weekly
    rate; it limits dollars, not paid weeks. Thus a partial claimant may
    receive payments after 26 claimed weeks until exhausting the dollar limit
    or benefit year.

    weeks_unemployed counts the effective weeks claimed (§ 523): weeks with
    no paid services, and weeks of part-time work paid less than the weekly
    benefit rate plus the partial benefit credit. The first effective week is
    the unpaid waiting week. ny_ui_gross_weekly_earnings describes one
    representative claimed week and applies to every claimed week, the
    waiting week included.

    One claim per year: annual inputs describe one claim whose 52-week benefit
    year (§ 521) the simulated year covers. A claim crossing January 1 is
    computed as a new claim in each year, with a new waiting week and maximum
    amount, so year-by-year runs charge a second waiting week and can pay more
    than one benefit year allows. The claim-history inputs do carry over: a
    later year without its own values keeps the last ones entered, in the same
    dollars. For a claim that continues past January 1, keep the history it
    was filed with, and enter its high-quarter, second-high-quarter and
    base-period wages again: unlike the history, they grow with incomes when
    carried over, which can raise the weekly rate. Also enter the new year's
    own weeks_unemployed, which otherwise keeps the last number entered, and
    ny_ui_gross_weekly_earnings, which grows with incomes when carried over, so
    enter it even if it has not changed. For a different claim, enter that
    claim's own history: the claim you described before this one is now the
    earlier one if it was valid. Set the history inputs to false and zero only
    if no valid New York claim came before.

    Parameters are read on January 1. The October 6, 2025 $869 maximum
    therefore first applies to the 2026 YEAR model. The § 590(5)(a) step to
    50% of the average weekly wage scheduled for October 5, 2026 did not take
    effect: § 590(5)(b) suspends a scheduled increase in a year when the fund
    did not reach 30% of the average high cost multiple on at least one day
    from April 1 to June 30, and NYSDOL still pays a $869 maximum. The model
    therefore uses $869 in 2026 and 2027; a later October increase would reach
    the YEAR model the next January 1.

    Later claims. A claimant who has filed an earlier valid original claim
    "must have worked in employment and been paid remuneration for such work
    since the beginning of such previous claim in an amount equal to at least
    ten times the claimant's weekly benefit rate in order to be able to file a
    subsequent valid original claim" (§ 527(6)). A claimant who falls short
    gets no benefits. Enter that history in
    unemployment_insurance_has_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an
    earlier claim. The defaults describe a first claim.
    - Which earlier claim: the latest valid original claim under New York's
      law, even if it paid nothing. A claim refused for too little pay, or
      filed on a date within a disqualification or suspension, was not valid
      and does not count here (§ 527(1)(b) and (d)). The model treats a
      disqualification decided after filing the same way if it covers the
      filing date. A disqualification has its own test of ten times the weekly
      benefit rate (§ 593(1)-(3)), which the model leaves out. A claim under
      another state's law does not count.
    - Prior rate: the law does not say which claim's rate applies. The model
      uses the earlier claim's, as an appellate court did in 2009 (63 AD3d
      1357) without discussing the choice, and as a Department notice to
      claimants who had filed in 2020 appears to. Enter the full rate last in
      effect, before any reduction for earnings, a pension or workers'
      compensation; using the full, last rate is the model's choice. The
      Department recalculated the rates of running claims when the maximum
      rose from $504 to $869 on October 6, 2025. A claimant with an earlier
      claim whose rate is left at zero gets no benefits.
    - Wages to count: pay for work done since the earlier claim began, if it
      was paid before the new claim was filed. Count from "the beginning of
      such previous claim", which the model takes to be the date the earlier
      claim took effect. Its benefit year can start later: on "the first Monday
      after" filing in § 521, though the Appeal Board's hearing manual starts
      it on the Monday of the filing week.
    - Wages to leave out: self-employment income; pay for work done before the
      earlier claim began; the sickness, disability and retirement payments
      that § 517(2)(a), (c) and (d) exclude; and dismissal payments
      (§ 517(2)(h)). For the rule that bars benefits in some weeks of
      dismissal pay, § 591(6)(b) defines dismissal pay as payments "due to his
      or her separation from service" and excludes accrued leave from it.
    - Pay from an employer the claimant lost work with through misconduct:
      § 527(1)(d) leaves it out of the base period. Section 527(6) does not
      repeat that, so whether it counts here is not settled. The model counts
      whatever is entered.
    - Pay without work: an appellate court upheld leaving out pay during a
      suspension in which the claimant did no work (No. 531746, 2021), and the
      Appeal Board left out back pay for a period the claimant did not work
      (A.B. 595344, 2017). Each decision rests on its own facts. Whether pay
      for leave earned since the earlier claim counts is not settled.
    - Work in another state: count it if New York's law covers the job.
      Section 511(2)-(5) can cover work done elsewhere: for example, all of a
      worker's service when it is localized in New York, and some service
      directed from New York on which no other state's law requires
      contributions.
    - Work covered only by another state's law: not settled. It is not
      employment under § 511, and § 517(2)(i) leaves out pay from an employer
      liable for neither contributions nor payments in lieu of them under New
      York's law. But § 536(2)(b) authorizes arrangements under which work and
      pay that count under another state's law count here, and a 1998
      Department policy treats "any employment defined in another state" as
      employment "for all purposes". The Appeal Board upheld the policy for
      ending a disqualification and set aside whether such work could support
      a valid original claim (A.B. 462,249). We found no decision on this
      test. The model counts whatever is entered.
    - Federal civilian service and qualifying active military service assigned
      to New York count as if New York's law covered them (5 U.S.C. §§ 8502(b)
      and 8521). For military service, enter the pay and allowances in the
      federal schedule that § 8521(a)(2) describes, not actual pay or basic
      pay alone. Use the pay grade at the latest discharge or release, and the
      schedule that applied when the first claim for the new benefit year was
      filed.
    - Pay for work after the new claim is filed does not count. A claimant can
      file again after earning and being paid enough; then describe the later
      claim.
    - Do not mark this claim's own benefit year as an earlier one when the
      claim crosses January 1.

    Partial benefits follow the statute's earnings rule. Ch. 277 of 2021 § 33,
    as amended by Ch. 56 of 2024 Part Z, put it in force no later than
    February 1, 2025, when the hours-based days-of-employment rule of its § 31
    was deemed repealed. NYSDOL's partial-unemployment page still described
    hours-based rules on October 19, 2026; its page for the Unemployment
    Services system, launched November 12, 2026, says hours do not matter. For
    most of 2026 the model's partial payments therefore differ from what
    NYSDOL paid (source-conflict candidate
    us-ny:ui-partial-benefit-hours-tiers).

    Not modeled: alternate and extended base periods; the rules that the
    earlier benefit year must have expired (§ 527(1)(c)) and that pay used to
    establish an earlier claim cannot be used again (§ 527(5)), and the
    exclusion of pay from an employer the claimant lost work with through
    misconduct (§ 527(1)(d)), so leave both kinds of pay out of the
    base-period inputs; § 590(12) rate reconsideration; benefit-year dates
    within a calendar year; non-monetary eligibility; disqualifications;
    pension, severance and workers' compensation offsets; Extended Benefits
    and training extensions (the § 590(4) exceptions for §§ 601 and 599(2));
    work sharing; combined-wage and interstate claims; and earnings that vary
    by week. The § 590(5)(a) $100 weekly floor is not encoded; it never binds,
    because the $3,500 high-quarter minimum gives at least $3,500 / 25 = $140.
    No dependents' allowance was found in the sourced Article 18 provisions.
    The wage and claim-history inputs default to zero or false and are not
    imputed, so this program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "New York Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ny_ui_monetarily_eligible"
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/521",
        "https://www.nysenate.gov/legislation/laws/LAB/523",
        "https://www.nysenate.gov/legislation/laws/LAB/527",
        "https://www.nysenate.gov/legislation/laws/LAB/590",
        # Which pay counts toward the § 527(6) work requirement
        "https://www.nysenate.gov/legislation/laws/LAB/511",
        "https://www.nysenate.gov/legislation/laws/LAB/517",
        "https://www.nysenate.gov/legislation/laws/LAB/536",
        "https://www.nysenate.gov/legislation/laws/LAB/591",
        "https://www.nysenate.gov/legislation/laws/LAB/593",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        # The 1998 policy, and A.B. 462,249
        "https://dol.ny.gov/system/files/documents/2025/10/a-750-2100-series.pdf#page=2",
        # No. 531746 (3d Dept 2021)
        "https://decisions.courts.state.ny.us/ad3/Decisions/2021/531746.pdf",
        # A.B. 595344
        "https://uiappeals.ny.gov/system/files/documents/595344-appeal-decision.pdf",
        # Appeal Board hearing manual, Part 2, chapter 17
        "https://uiappeals.ny.gov/system/files/documents/2025/05/part-2-chapter-17-valid-original-claim.pdf",
        # The October 2025 increase in the maximum rate
        "https://dol.ny.gov/MBR",
        # Ch. 56 of 2024, Part Z (PDF page 80)
        "https://legislation.nysenate.gov/pdf/bills/2023/S8306C#page=80",
        # 63 AD3d 1357 (2009)
        "https://caselaw.findlaw.com/court/ny-supreme-court/1445893.html",
        # Undated Department notice to claimants who had filed in 2020
        "https://content.govdelivery.com/landing_pages/22022/4b7f0305de7d08df75f9e24970b96d8c",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance
        claimed = person("weeks_unemployed", period)
        paid_weeks = max_(claimed - p.waiting_weeks, 0)
        payable = person("ny_ui_weekly_payable", period)
        maximum = person("ny_ui_maximum_benefit_amount", period)
        return min_(payable * paid_weeks, maximum)
