from policyengine_us.model_api import *


class ny_supplemental_tax_incremental_benefit(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York supplemental tax incremental benefit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/601",
        # PDF pages 34-36, 38
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=34",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        taxable_income = tax_unit("ny_taxable_income", period)
        main_income_tax = tax_unit("ny_main_income_tax", period)
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        tax = parameters(period).gov.states.ny.tax.income
        p = tax.supplemental.incremental_benefit
        rates = tax.main
        # Each filing status's table starts at the bracket that holds the AGI
        # floor. Below it, the statute ("Provided, however") puts that
        # bracket's rate times taxable income, less the main tax, in place of
        # the table's amount. Its first row is "greater than" the boundary.
        above_agi_floor = np.array([tax.supplemental.min_agi + 1])
        in_each_status = [
            filing_status == status.SINGLE,
            filing_status == status.JOINT,
            filing_status == status.HEAD_OF_HOUSEHOLD,
            filing_status == status.SURVIVING_SPOUSE,
            filing_status == status.SEPARATE,
        ]
        schedules = [
            rates.single,
            rates.joint,
            rates.head_of_household,
            rates.surviving_spouse,
            rates.separate,
        ]
        first_row_start = select(
            in_each_status,
            [
                get_previous_threshold(above_agi_floor, s.thresholds)[0]
                for s in schedules
            ],
        )
        first_row_rate = select(
            in_each_status, [s.marginal_rates(above_agi_floor)[0] for s in schedules]
        )
        table_amount = select(
            in_each_status,
            [
                p.single.calc(taxable_income),
                p.joint.calc(taxable_income),
                p.head_of_household.calc(taxable_income),
                p.surviving_spouse.calc(taxable_income),
                p.separate.calc(taxable_income),
            ],
        )
        return where(
            taxable_income < first_row_start,
            taxable_income * first_row_rate - main_income_tax,
            table_amount,
        )
