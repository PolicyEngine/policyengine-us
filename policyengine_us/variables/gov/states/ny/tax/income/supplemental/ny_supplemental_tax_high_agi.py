from policyengine_us.model_api import *


def get_top_rate(scale):
    """Get the top marginal rate from a tax scale.

    For NY tax scales, the last threshold may be infinity for certain years.
    This function returns the rate of the last finite bracket instead.
    """
    if np.isinf(scale.thresholds[-1]):
        return scale.rates[-2]
    return scale.rates[-1]


class ny_supplemental_tax_high_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York supplemental tax under the high-AGI flat-rate computation"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/601",
        "https://www.tax.ny.gov/pdf/current_forms/it/it201i.pdf#page=35",
        "https://www.tax.ny.gov/pdf/current_forms/it/it201i.pdf#page=37",
        "https://www.tax.ny.gov/pdf/current_forms/it/it201i.pdf#page=39",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        taxable_income = tax_unit("ny_taxable_income", period)
        main_income_tax = tax_unit("ny_main_income_tax", period)
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        rates = parameters(period).gov.states.ny.tax.income.main
        top_rate = select(
            [
                filing_status == status.SINGLE,
                filing_status == status.JOINT,
                filing_status == status.HEAD_OF_HOUSEHOLD,
                filing_status == status.SURVIVING_SPOUSE,
                filing_status == status.SEPARATE,
            ],
            [
                get_top_rate(rates.single),
                get_top_rate(rates.joint),
                get_top_rate(rates.head_of_household),
                get_top_rate(rates.surviving_spouse),
                get_top_rate(rates.separate),
            ],
        )
        return taxable_income * top_rate - main_income_tax
