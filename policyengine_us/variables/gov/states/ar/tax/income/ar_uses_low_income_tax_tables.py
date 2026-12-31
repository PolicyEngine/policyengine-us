from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
    ar_regular_income_tax,
    joint_additional_tax_credit,
    lists_additional_tax_credit,
    low_income_table_income,
)


class ar_uses_low_income_tax_tables(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Whether the filer uses the low income tax tables"
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_and_AR1000NR_Instructions.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf",
        # Line 26: choose one table.
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=14",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ar.tax.income.rates.main
        person = tax_unit.members
        taxable_income = person("ar_taxable_income_joint", period)
        total_main_rate_person = max_(ar_regular_income_tax(taxable_income, p), 0)
        total_main_rate = tax_unit.sum(total_main_rate_person)
        low_income_tax = add(tax_unit, period, ["ar_low_income_tax_joint"])
        if not lists_additional_tax_credit(period, parameters):
            return total_main_rate > low_income_tax
        # The additional tax credit for qualified individuals falls with net
        # taxable income, which the low income table counts without a deduction.
        # So compare what is left after the credit.
        main_rate_credit = joint_additional_tax_credit(
            tax_unit, period, parameters, tax_unit.sum(taxable_income)
        )
        low_income_credit = joint_additional_tax_credit(
            tax_unit, period, parameters, low_income_table_income(tax_unit, period)
        )
        return total_main_rate - main_rate_credit > low_income_tax - low_income_credit
