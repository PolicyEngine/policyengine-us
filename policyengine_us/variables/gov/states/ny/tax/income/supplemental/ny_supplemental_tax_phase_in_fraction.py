from policyengine_us.model_api import *


class ny_supplemental_tax_phase_in_fraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York supplemental tax incremental benefit phase-in fraction"
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/601",
        "https://www.tax.ny.gov/pdf/current_forms/it/it201i.pdf#page=34",
        "https://www.tax.ny.gov/pdf/current_forms/it/it201i.pdf#page=36",
        "https://www.tax.ny.gov/pdf/current_forms/it/it201i.pdf#page=38",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        taxable_income = tax_unit("ny_taxable_income", period)
        agi = tax_unit("ny_agi", period)
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        tax = parameters(period).gov.states.ny.tax.income
        p = tax.supplemental
        rates = tax.main
        bracket_start = select(
            [
                filing_status == status.SINGLE,
                filing_status == status.JOINT,
                filing_status == status.HEAD_OF_HOUSEHOLD,
                filing_status == status.SURVIVING_SPOUSE,
                filing_status == status.SEPARATE,
            ],
            [
                get_previous_threshold(taxable_income, scale.thresholds)
                for scale in [
                    rates.single,
                    rates.joint,
                    rates.head_of_household,
                    rates.surviving_spouse,
                    rates.separate,
                ]
            ],
        )
        applicable_amount = max_(0, agi - max_(bracket_start, p.min_agi))
        return min_(1, applicable_amount / p.phase_in_length)
