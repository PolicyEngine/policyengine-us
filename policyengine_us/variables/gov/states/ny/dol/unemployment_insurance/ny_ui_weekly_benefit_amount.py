from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ny_ui_weekly_benefit_amount(Variable):
    """New York weekly benefit rate under N.Y. Labor Law § 590(5)(a).

    A high quarter of $3,575 or less gives one twenty-fifth of it. Above
    $3,575, a claimant with remuneration in all four base-period quarters gets
    one twenty-sixth of the high quarter; a claimant with remuneration in two
    or three quarters gets one twenty-sixth of the high quarter when it is
    $4,000 or less, and otherwise one twenty-sixth of the average of the two
    highest quarters. A high quarter above $3,575 gives at least $143. The
    result is lowered once to a whole dollar and capped at the maximum
    weekly benefit amount in force on January 1 of the simulated year.
    """

    value_type = float
    entity = Person
    label = "New York UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ny_ui_monetarily_eligible"
    reference = "https://www.nysenate.gov/legislation/laws/LAB/590"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance.wba
        quarters = person("ny_ui_quarters_with_wages", period)
        # Convert once to integer cents so binary floating point cannot move a
        # value across a threshold or the statute's final whole-dollar floor.
        high_cents = whole_cents(person("ny_ui_high_quarter_wages", period)).astype(int)
        second_cents = whole_cents(
            person("ny_ui_second_high_quarter_wages", period)
        ).astype(int)
        low = high_cents <= p.low_high_quarter_threshold * 100
        four_quarters = quarters == 4
        two_or_three_standard = (~four_quarters) & (
            high_cents > p.two_quarter_threshold * 100
        )
        raw = where(
            low,
            high_cents // (p.low_remuneration_divisor * 100),
            where(
                two_or_three_standard,
                (high_cents + second_cents) // (2 * p.standard_divisor * 100),
                high_cents // (p.standard_divisor * 100),
            ),
        )
        floored = where(low, raw, max_(raw, p.formula_minimum))
        # Section 590(5)(a) lowers a non-whole-dollar result once, after computing the rate.
        return min_(floored, p.max_amount)
