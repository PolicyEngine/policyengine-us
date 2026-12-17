from policyengine_us.model_api import *


class ok_income_tax_before_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma income tax before credits"
    unit = USD
    definition_period = YEAR
    reference = (
        # 2025 Form 511 instructions, tax table and tax computation
        # PDF pages 27-38
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=27",
        # 2026 Form 511 instructions, tax table and tax computation
        # PDF pages 25-35
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=25",
        # 68 O.S. 2355, tax rates
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=92565",
        # HB 2764 (Laws 2025, c. 307), 68 O.S. 2355(D) brackets for 2026
        # PDF pages 11-12
        "https://www.oklegislature.gov/cf_pdf/2025-26%20ENR/hB/HB2764%20ENR.PDF#page=11",
    )
    defined_for = StateCode.OK
    documentation = """
    Oklahoma income tax computed using graduated marginal rate brackets.
    The tax is calculated based on Oklahoma taxable income and filing status.

    2026 Tax Rate Structure (Single filers):
    - 0% on first $3,750
    - 2.5% on $3,750 to $4,900
    - 3.5% on $4,900 to $7,200
    - 4.5% on income over $7,200

    Example calculation for single filer with $50,000 taxable income (2026):
    - $3,750 * 0 = $0.00
    - $1,150 * 0.025 = $28.75
    - $2,300 * 0.035 = $80.50
    - $42,800 * 0.045 = $1,926.00
    - Total tax: $2,035.25

    Note: Joint filers, heads of household and surviving spouses use doubled
    bracket thresholds ($7,500, $9,800 and $14,400).
    """

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        taxable_income = tax_unit("ok_taxable_income", period)
        p = parameters(period).gov.states.ok.tax.income.rates
        # Apply the appropriate rate schedule based on filing status
        return select(
            [
                filing_status == statuses.SINGLE,
                filing_status == statuses.SEPARATE,
                filing_status == statuses.JOINT,
                filing_status == statuses.SURVIVING_SPOUSE,
                filing_status == statuses.HEAD_OF_HOUSEHOLD,
            ],
            [
                p.single.calc(taxable_income),
                p.separate.calc(taxable_income),
                p.joint.calc(taxable_income),
                p.surviving_spouse.calc(taxable_income),
                p.head_of_household.calc(taxable_income),
            ],
        )
