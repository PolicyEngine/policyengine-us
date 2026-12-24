from policyengine_us.model_api import *


class ne_csrs_retirement_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Nebraska Civil Service Retirement System (CSRS) subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        # Neb. Rev. Stat. § 77-2716(20) (LB 754): excludes federal CSRS
        # annuities starting in 2024 to the extent included in federal AGI.
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2716",
        # 2025 Nebraska Form 1040N Booklet, Schedule I line 38.
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2025/f_Individual_Income_Tax_Booklet.pdf#page=27",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # Neb. Rev. Stat. § 77-2716(20) subtracts federal CSRS annuities only
        # to the extent included in federal AGI. Dependents' income is not in
        # the filer's federal AGI, and bounding by taxable_public_pension_income
        # keeps the subtraction within federally taxable public pension income
        # (csrs_retirement_pay is a memo input not added directly to federal AGI).
        qualifying_csrs = min_(
            person("csrs_retirement_pay", period),
            person("taxable_public_pension_income", period),
        )
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return tax_unit.sum(max_(0, qualifying_csrs) * head_or_spouse)
