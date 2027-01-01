from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    payments_count_on_return,
)


class interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Interest deduction"
    unit = USD
    documentation = (
        "Interest expenses deducted from taxable income, including deductible "
        "mortgage insurance premiums (Schedule A line 8d)."
    )
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/163"

    def formula(tax_unit, period, parameters):
        # Keep direct filer overrides of total interest. For dependents keep
        # only the mortgage component allocated by the existing share rule.
        eligible = payments_count_on_return(tax_unit, period)
        interest = where(
            eligible,
            tax_unit.members("deductible_interest_expense", period),
            tax_unit.members("deductible_mortgage_interest", period),
        )
        return tax_unit.sum(interest) + tax_unit(
            "deductible_mortgage_insurance_premiums", period
        )
