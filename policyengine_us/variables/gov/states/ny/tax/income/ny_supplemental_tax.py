from policyengine_us.model_api import *


def get_last_finite_threshold(scale):
    """Get the last non-infinity threshold from a tax scale.

    For NY tax scales, the last threshold may be infinity for certain years.
    This function returns the last finite threshold value instead.
    """
    thresholds = scale.thresholds
    if np.isinf(thresholds[-1]):
        return thresholds[-2]
    return thresholds[-1]


class ny_supplemental_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY supplemental income tax"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/601",
        # PDF pages 34-39
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=34",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        agi = tax_unit("ny_agi", period)
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        tax = parameters(period).gov.states.ny.tax.income
        rates = tax.main
        # NOTE: the flat-rate computation applies when AGI exceeds the last
        # finite threshold of the filing status's rate schedule.
        high_agi_threshold = select(
            [
                filing_status == status.SINGLE,
                filing_status == status.JOINT,
                filing_status == status.HEAD_OF_HOUSEHOLD,
                filing_status == status.SURVIVING_SPOUSE,
                filing_status == status.SEPARATE,
            ],
            [
                get_last_finite_threshold(rates.single),
                get_last_finite_threshold(rates.joint),
                get_last_finite_threshold(rates.head_of_household),
                get_last_finite_threshold(rates.surviving_spouse),
                get_last_finite_threshold(rates.separate),
            ],
        )
        high_agi_tax = tax_unit("ny_supplemental_tax_high_agi", period)
        if tax.supplemental.in_effect:
            recapture_base = tax_unit("ny_supplemental_tax_recapture_base", period)
            incremental_benefit = tax_unit(
                "ny_supplemental_tax_incremental_benefit", period
            )
            phase_in_fraction = tax_unit(
                "ny_supplemental_tax_phase_in_fraction", period
            )
            general_tax = recapture_base + phase_in_fraction * incremental_benefit
        else:
            general_tax = 0
        return where(agi > high_agi_threshold, high_agi_tax, general_tax)
