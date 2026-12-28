from policyengine_us.model_api import *


class aca_required_contribution_percentage(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA PTC phase-out rate (i.e., IRS Form 8962 'applicable figure')"
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/36B#b_3_A",
        "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(g)(1)",
        "https://www.irs.gov/pub/irs-prior/i8962--2014.pdf#page=7",
    )

    def formula(tax_unit, period, parameters):
        magi_frac = tax_unit("aca_magi_fraction", period)
        p = parameters(period).gov.aca.required_contribution_percentage

        # Get bracket boundaries and rates
        thresholds = np.array(p.threshold)
        initial_rates = np.array(p.initial)
        final_rates = np.array(p.final)

        # Find which bracket each household falls into
        # searchsorted returns index where magi_frac would be inserted
        # subtract 1 to get the bracket index (clamped to valid range)
        # Note: there are len(thresholds)-1 brackets (rate arrays are 1 shorter than thresholds)
        bracket_idx = clip(
            np.searchsorted(thresholds, magi_frac, side="right") - 1,
            0,
            len(initial_rates) - 1,
        )

        # Get bracket boundaries for interpolation
        bracket_start = thresholds[bracket_idx]
        # For the last bracket, use a dummy end value (won't affect result since initial=final)
        # Need to use min_ to avoid index errors with vectorized operations
        next_idx = min_(bracket_idx + 1, len(thresholds) - 1)
        bracket_end = where(
            bracket_idx < len(thresholds) - 1,
            thresholds[next_idx],
            bracket_start + 1,  # Dummy value for last bracket
        )

        # Calculate position within bracket (0 to 1)
        bracket_width = bracket_end - bracket_start
        position = where(
            bracket_width > 0,
            (magi_frac - bracket_start) / bracket_width,
            0,
        )
        position = clip(position, 0, 1)

        # Interpolate between initial and final rates
        initial = initial_rates[bracket_idx]
        final = final_rates[bracket_idx]
        interpolated = initial + position * (final - initial)
        # 26 CFR 1.36B-3(g)(1): the applicable percentage "increases on a
        # sliding scale in a linear manner and is rounded to the nearest
        # one-hundredth of one percent". A half step rounds up: in
        # 1.36B-3(g)(3) Example 1, 275% falls halfway between 8.05 and 9.5
        # (8.775) and the applicable percentage is 8.78. Form 8962's Table 2
        # does the same (301% of the 2023 guideline gives 6.03% for 2024).
        # Inputs are stored in single precision, so a half step such as
        # 6.335% can arrive just under it; at whole percentage points of the
        # poverty line, rates never fall within 0.0001 of a half step
        # otherwise.
        hundredths_of_a_percent = interpolated * 10_000
        applicable_figure = np.floor(hundredths_of_a_percent + 0.5 + 1e-4) / 10_000

        # Cast to bool: single_amount bool brackets return int (0/1), which
        # would make the ~ below a bitwise negation instead of a logical one.
        income_eligible = (
            parameters(period)
            .gov.aca.ptc_income_eligibility.calc(magi_frac)
            .astype(bool)
        )
        above_fpl_limit = magi_frac > thresholds[-1]
        capped_out = above_fpl_limit & ~income_eligible
        return where(capped_out, 0, applicable_figure)
