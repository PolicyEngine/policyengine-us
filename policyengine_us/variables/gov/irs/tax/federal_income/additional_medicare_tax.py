from policyengine_us.model_api import *


class additional_medicare_tax(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Additional Medicare Tax"
    unit = USD
    documentation = (
        "Additional Medicare Tax from Form 8959 (included in payrolltax), on "
        "the Medicare wages and self-employment income of the head and, on a "
        "joint return, the spouse. A tax unit dependent's wages are reported "
        "on the dependent's own Form W-2 and own return, so they are left out."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s3101/#b-2",
        "https://uscode.house.gov/us/usc/t26/s1401/#b-2",
        "https://www.irs.gov/pub/irs-prior/i8959--2024.pdf#page=3",
    )

    def formula(tax_unit, period, parameters):
        amc = parameters(period).gov.irs.payroll.medicare.additional
        # Wage and self-employment income are taxed the same.
        wages = tax_unit("additional_medicare_tax_wages", period)
        net_self_employment = tax_unit_non_dep_sum(
            "taxable_self_employment_income", tax_unit, period
        )
        exclusion = amc.exclusion[tax_unit("filing_status", period)]
        base = max_(0, wages + net_self_employment - exclusion)
        return amc.rate * base
