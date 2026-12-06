from policyengine_us.model_api import *
from policyengine_core.taxscales import MarginalRateTaxScale


def get_last_finite_threshold(scale):
    """Get the last non-infinity threshold from a tax scale.

    For NY tax scales, the last threshold may be infinity for certain years.
    This function returns the last finite threshold value instead.
    """
    thresholds = scale.thresholds
    if np.isinf(thresholds[-1]):
        return thresholds[-2]
    return thresholds[-1]


def get_top_rate(scale):
    """Get the top marginal rate from a tax scale."""
    if np.isinf(scale.thresholds[-1]):
        return scale.rates[-2]
    return scale.rates[-1]


class ny_supplemental_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY supplemental income tax"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        ny_taxable_income = tax_unit("ny_taxable_income", period)
        ny_agi = tax_unit("ny_agi", period)
        ny_main_income_tax = tax_unit("ny_main_income_tax", period)
        tax = parameters(period).gov.states.ny.tax.income
        p = tax.supplemental

        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        statuses = [
            status.SINGLE,
            status.JOINT,
            status.HEAD_OF_HOUSEHOLD,
            status.SURVIVING_SPOUSE,
            status.SEPARATE,
        ]
        in_each_status = [filing_status == s for s in statuses]

        rates = tax.main
        single = rates.single
        joint = rates.joint
        hoh = rates.head_of_household
        surviving_spouse = rates.surviving_spouse
        separate = rates.separate
        scales = [single, joint, hoh, surviving_spouse, separate]

        previous_agi_threshold = select(
            in_each_status,
            [
                get_previous_threshold(ny_taxable_income, scale.thresholds)
                for scale in scales
            ],
        )

        applicable_amount = max_(0, ny_agi - max_(previous_agi_threshold, p.min_agi))

        phase_in_fraction = min_(
            1,
            applicable_amount / p.phase_in_length,
        )

        # For AGI above the high threshold, apply flat top rate to all income
        # Get the last finite threshold from each scale (handles infinity in 2022+)
        high_agi_threshold = select(
            in_each_status,
            [get_last_finite_threshold(scale) for scale in scales],
        )
        high_agi_rate = select(
            in_each_status,
            [get_top_rate(scale) for scale in scales],
        )

        supplemental_tax_high_agi = (
            ny_taxable_income * high_agi_rate - ny_main_income_tax
        )

        if p.in_effect:
            recapture_base = select(
                in_each_status,
                [
                    p.recapture_base.single.calc(ny_taxable_income),
                    p.recapture_base.joint.calc(ny_taxable_income),
                    p.recapture_base.head_of_household.calc(ny_taxable_income),
                    p.recapture_base.surviving_spouse.calc(ny_taxable_income),
                    p.recapture_base.separate.calc(ny_taxable_income),
                ],
            )

            incremental_benefit = select(
                in_each_status,
                [
                    p.incremental_benefit.single.calc(ny_taxable_income),
                    p.incremental_benefit.joint.calc(ny_taxable_income),
                    p.incremental_benefit.head_of_household.calc(ny_taxable_income),
                    p.incremental_benefit.surviving_spouse.calc(ny_taxable_income),
                    p.incremental_benefit.separate.calc(ny_taxable_income),
                ],
            )

            supplemental_tax_table = (
                recapture_base + phase_in_fraction * incremental_benefit
            )

            # Below the first table row (taxable income under the lower
            # bound of the rate-schedule bracket that holds the $107,650
            # AGI floor), the statute replaces the fixed incremental benefit
            # with the difference between that bracket's rate times taxable
            # income and the tax table computation, times the phase-in
            # fraction. Tax Law 601(d-4)(1)(A)(iv), (2)(A)(iv) and
            # (3)(A)(iv) "Provided, however"; IT-201-I worksheets 1, 7, 12.
            # The statute's first row starts "greater than" the bracket
            # boundary, so look just above the $107,650 AGI floor.
            floor_income = np.array([p.min_agi + 1])
            first_row_threshold = select(
                in_each_status,
                [
                    get_previous_threshold(floor_income, scale.thresholds)[0]
                    for scale in scales
                ],
            )
            first_row_rate = select(
                in_each_status,
                [scale.marginal_rates(floor_income)[0] for scale in scales],
            )
            supplemental_tax_below_table = phase_in_fraction * max_(
                0, ny_taxable_income * first_row_rate - ny_main_income_tax
            )
            supplemental_tax_general = where(
                ny_taxable_income < first_row_threshold,
                supplemental_tax_below_table,
                supplemental_tax_table,
            )

            return where(
                ny_agi > high_agi_threshold,
                supplemental_tax_high_agi,
                supplemental_tax_general,
            )

        return where(
            ny_agi > high_agi_threshold,
            supplemental_tax_high_agi,
            0,
        )
