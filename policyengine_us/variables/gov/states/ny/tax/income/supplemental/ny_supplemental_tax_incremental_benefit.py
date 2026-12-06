from policyengine_us.model_api import *


class ny_supplemental_tax_incremental_benefit(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York supplemental tax incremental benefit"
    unit = USD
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
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        p = parameters(period).gov.states.ny.tax.income.supplemental.incremental_benefit
        return select(
            [
                filing_status == status.SINGLE,
                filing_status == status.JOINT,
                filing_status == status.HEAD_OF_HOUSEHOLD,
                filing_status == status.SURVIVING_SPOUSE,
                filing_status == status.SEPARATE,
            ],
            [
                p.single.calc(taxable_income),
                p.joint.calc(taxable_income),
                p.head_of_household.calc(taxable_income),
                p.surviving_spouse.calc(taxable_income),
                p.separate.calc(taxable_income),
            ],
        )
