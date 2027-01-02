from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class pa_ui_weekly_benefit_amount(Variable):
    """Weekly benefit rate under Pennsylvania Unemployment Compensation Law § 404(a)-(c) and (e)(1)-(2) (43 P.S. § 804).

    The rate is the greater of the Part B amount on the benefit-table line
    whose Part A range holds the highest quarterly wages and 50% of the
    full-time weekly wage, rounded down to a whole dollar (§ 404(a)(1)).

    The model generates the table from its parameters. Lines are $25 wide
    from $1,688. Part B is $68 on the first line and rises $1 a line, except
    that $98, $147, ..., $588 each appear on two lines. The line that reaches
    the $605 maximum reads "$15,388 or more". Part C, the qualifying wages, is
    (first Part A entry + $24) x 100 / 63, rounded up to a whole dollar
    (§ 404(e)(2)(i)(B)(IV)(a)). All 548 lines and the top line match the 2026
    table (56 Pa.B. 448). The table repeats $588 where
    § 404(e)(2)(i)(B)(III) extends Part B in $1 steps; the model follows the
    table (candidate us-pa:ui-benefit-table-repeated-588-rate).

    Base-year wages must reach Part C on the rate's line (§ 404(c)). For the
    table rate that is the line of the highest quarterly wages
    (34 Pa. Code § 65.111(b)). For the 50% rate and for a lower rate under
    § 404(a)(3), it is the first line showing that rate. On the top line,
    Part C is the amount § 401(a)(2) requires: at least 37% of base-year
    wages paid outside the highest quarter. If base-year wages fall short for
    the 50% rate, the table rate applies (§ 404(a)(2)). If they fall short
    for a table rate below the maximum but reach Part C for one of the next
    two lower rates, the rate is the higher of those (§ 404(a)(3)); a
    claimant on the second line of a repeated rate who misses that line's
    Part C therefore drops to the next lower rate. The variable is zero when
    base-year wages qualify for no rate. Below the top line every Part C is
    at least the line's last Part A entry divided by 0.63, so meeting it also
    meets § 401(a)(2)'s 37% test, which does not apply to a § 404(a)(3)
    rate.

    Act 55 of 2025 moved the averaged high-quarter rule of § 404(e)(2)(v) to
    calendar years 2029 and later, so § 404(b)'s actual highest quarter
    applies in 2026.

    As an input-validation check rather than a statutory eligibility test,
    the model also requires the wage inputs to be capable of describing a
    real four-quarter base year: highest-quarter wages cannot exceed total
    base-year wages, and total base-year wages cannot exceed four times the
    rounded highest-quarter wages plus $2. The $2 tolerance allows each of
    four quarters to differ by up to half a dollar when § 404(b) rounds the
    highest quarter to the nearest dollar. An inconsistent record receives
    no rate under either the table or full-time-wage route.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI weekly benefit rate"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=132",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=153",
        "https://www.pacodeandbulletin.gov/Display/pabull?file=/secure/pabulletin/data/vol56/56-3/88.html",
        "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/034/chapter65/s65.111.html",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/benefit-guide.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance
        first_entry = int(p.wba.first_high_quarter)
        width = int(p.wba.bracket)
        min_rate = int(p.wba.min_amount)
        max_rate = int(p.wba.max_amount)
        # Generate the table (§ 404(e)(1)-(2)). Line k covers highest
        # quarterly wages from first_entry + k * width through
        # first_entry + k * width + width - 1. Part B is min_rate + k less one
        # for each repeated line before it, and the first line at the maximum
        # rate is the "or more" line.
        lines = np.arange(2 * (max_rate - min_rate) + 2)
        unrepeated = min_rate + lines
        repeats = max_(
            (unrepeated - int(p.wba.repeat_offset)) // int(p.wba.repeat_interval),
            0,
        )
        line_rates = min_(unrepeated - repeats, max_rate)
        top_line = np.searchsorted(line_rates, max_rate)
        # Part C in whole dollars: (first entry + $24) x 100 / 63, rounded up.
        share = int(round(p.eligibility.qualifying_wage_share * 10_000))
        line_last_entry = first_entry + width * lines + width - 1
        line_qualifying = -(-line_last_entry * 10_000 // share)

        # Read each amount once as whole cents. The table and the full-time wage
        # take the nearest dollar, with a half dollar rounded up.
        high_quarter_cents = whole_cents(
            max_(person("pa_ui_high_quarter_wages", period), 0)
        ).astype(int)
        high_quarter = (high_quarter_cents + 50) // 100
        base_cents = whole_cents(
            max_(person("pa_ui_base_period_wages", period), 0)
        ).astype(int)
        consistent_wages = (high_quarter_cents <= base_cents) & (
            base_cents <= (4 * high_quarter + 2) * 100
        )
        outside_share = int(round(p.eligibility.outside_high_quarter_share * 10_000))
        meets_outside_share = (
            base_cents * (10_000 - outside_share) >= high_quarter * 100 * 10_000
        )

        def qualifies(line):
            # On the top line, Part C is the amount § 401(a)(2) requires.
            return where(
                line < top_line,
                base_cents >= line_qualifying[min_(line, top_line)] * 100,
                meets_outside_share,
            )

        on_table = high_quarter >= first_entry
        high_quarter_line = min_(max_(high_quarter - first_entry, 0) // width, top_line)
        table_rate = where(on_table, line_rates[high_quarter_line], 0)

        # § 404(a)(1)(2) and 34 Pa. Code § 65.115: 50% of the full-time
        # weekly wage computed to the nearest dollar, rounded down.
        full_time_cents = whole_cents(
            max_(person("pa_ui_full_time_weekly_wage", period), 0)
        ).astype(int)
        full_time_wage = (full_time_cents + 50) // 100
        wage_share = int(round(p.wba.full_time_wage_rate * 10_000))
        wage_rate = min_(full_time_wage * wage_share // 10_000, max_rate)
        # § 404(a)(2): the 50% rate stands only if base-year wages qualify.
        use_wage_rate = (wage_rate > table_rate) & qualifies(
            np.searchsorted(line_rates, wage_rate)
        )

        # § 404(a)(3): next two lower rates, each read at its first line.
        one_lower = table_rate - 1
        two_lower = table_rate - 2
        qualifies_table = on_table & qualifies(high_quarter_line)
        steps_down = on_table & ~qualifies_table & (table_rate < max_rate)
        qualifies_one_lower = (one_lower >= min_rate) & qualifies(
            np.searchsorted(line_rates, one_lower)
        )
        qualifies_two_lower = (two_lower >= min_rate) & qualifies(
            np.searchsorted(line_rates, two_lower)
        )
        table_result = select(
            [
                qualifies_table,
                steps_down & qualifies_one_lower,
                steps_down & qualifies_two_lower,
            ],
            [table_rate, one_lower, two_lower],
            0,
        )
        return where(
            consistent_wages,
            where(use_wage_rate, wage_rate, table_result),
            0,
        )
