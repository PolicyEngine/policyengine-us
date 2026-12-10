from policyengine_us.model_api import *


class ny_ui(Variable):
    """Annual New York regular Unemployment Insurance benefit.

    Implements monetary eligibility (§ 527(1)(d)), the weekly benefit rate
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
    year (§ 521) the simulated year covers. Nothing carries across January 1;
    a cross-year claim is treated as a new claim, including a new waiting week
    and maximum amount, so year-by-year runs can pay more than one benefit
    year allows. Parameters are read on January 1. The October 6, 2025 $869
    maximum therefore first applies to the 2026 YEAR model. The § 590(5)(a)
    step to 50% of the average weekly wage scheduled for October 5, 2026 did
    not take effect: § 590(5)(b) suspends a scheduled increase in a year when
    the fund did not reach 30% of the average high cost multiple on at least
    one day from April 1 to June 30, and NYSDOL still pays a $869 maximum. The
    model therefore uses $869 in 2026 and 2027; a later October increase would
    reach the YEAR model the next January 1.

    Partial benefits follow the statute's earnings rule. Ch. 277 of 2021 § 33,
    as amended by Ch. 56 of 2024 Part Z, put it in force no later than
    February 1, 2025, when the hours-based days-of-employment rule of its § 31
    was deemed repealed. NYSDOL's partial-unemployment page still described
    hours-based rules on October 19, 2026; its page for the Unemployment
    Services system, launched November 12, 2026, says hours do not matter. For
    most of 2026 the model's partial payments therefore differ from what
    NYSDOL paid (source-conflict candidate us-ny:ui-partial-benefit-hours-tiers).

    Not modeled: alternate and extended base periods; § 527(6) subsequent-claim
    work; § 590(12) rate reconsideration; benefit-year dates within a calendar
    year; non-monetary eligibility; disqualifications; pension, severance and
    workers' compensation offsets; Extended Benefits and training extensions
    (the § 590(4) exceptions for §§ 601 and 599(2)); work sharing;
    combined-wage and interstate claims; and earnings that vary by week. The
    § 590(5)(a) $100 weekly floor is not encoded; it never binds, because the
    $3,500 high-quarter minimum gives at least $3,500 / 25 = $140. No
    dependents' allowance was found in the sourced Article 18 provisions. Wage
    inputs default to zero and are not imputed, so this program is inert in
    dataset runs.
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
        "https://www.nysenate.gov/legislation/laws/LAB/590",
        # Ch. 56 of 2024, Part Z (PDF page 80)
        "https://legislation.nysenate.gov/pdf/bills/2023/S8306C#page=80",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance
        claimed = person("weeks_unemployed", period)
        paid_weeks = max_(claimed - p.waiting_weeks, 0)
        payable = person("ny_ui_weekly_payable", period)
        maximum = person("ny_ui_maximum_benefit_amount", period)
        return min_(payable * paid_weeks, maximum)
