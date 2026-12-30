from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.tax.income._return_dependents import (
    return_dependents,
)


class ma_part_b_taxable_income_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part B taxable income exemption"
    unit = USD
    definition_period = YEAR
    reference = "https://www.mass.gov/info-details/personal-income-tax-exemptions"
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        tax = parameters(period).gov.states.ma.tax.income
        # (B)(a)(3): Taxes for retirement programs.
        # NB: The law only mentions FICA and FRRA, but mass.gov includes SECA.
        # https://www.mass.gov/service-details/learn-about-business-and-professional-income
        person = tax_unit.members
        filing_status = tax_unit("ma_filing_status", period)
        # (B)(b): Exemptions.
        # (1A) and (2A): Personal exemption based on filing status.
        personal_exemption = tax.exemptions.personal[filing_status]
        # (1B) and (2B): Blind exemptions.
        blind = person("is_blind", period)
        dependent, _ = return_dependents(person, period, parameters)
        count_blind = tax_unit.sum(~dependent & blind)
        blind_exemption = tax.exemptions.blind * count_blind
        # (1C) and (2C): Aged exemptions.
        age = person("age", period)
        count_aged = tax_unit.sum(~dependent & (age >= tax.exemptions.aged.age))
        aged_exemption = tax.exemptions.aged.amount * count_aged
        # (3): Dependent exemptions.
        dependent_exemption = tax_unit("ma_part_b_dependent_exemption", period)
        # (4): Medical expense deduction for itemizers.
        itemizes = tax_unit("tax_unit_itemizes", period)
        federal_medical_expense_deduction = tax_unit(
            "medical_expense_deduction", period
        )
        medical_dental_exemption = itemizes * federal_medical_expense_deduction
        adoption_fee_exemption = tax_unit("ma_adoption_fee_exemption", period)
        return (
            personal_exemption
            + dependent_exemption
            + aged_exemption
            + blind_exemption
            + medical_dental_exemption
            + adoption_fee_exemption
        )
