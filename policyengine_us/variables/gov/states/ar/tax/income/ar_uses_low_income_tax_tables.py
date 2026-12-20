from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
    ar_regular_income_tax,
)


def _ar_joint_additional_credit(tax_unit, period, parameters, joint_income):
    """Additional tax credit for qualified individuals on the joint path."""
    p = parameters(
        period
    ).gov.states.ar.tax.income.credits.additional_tax_credit_for_qualified_individuals
    filing_status = tax_unit("filing_status", period)
    joint = filing_status == filing_status.possible_values.JOINT
    multiplier = where(joint, p.joint_multiplier, 1)
    max_amount = p.max_amount * multiplier
    increment = max_(p.reduction.increment, 1)
    excess = max_(joint_income - p.reduction.start, 0)
    increments = np.ceil(excess / increment)
    reduction = increments * p.reduction.amount * multiplier
    return max_(max_amount - reduction, 0)


class ar_uses_low_income_tax_tables(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Whether the filer uses the low income tax tables"
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_and_AR1000NR_Instructions.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=25",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ar.tax.income.rates.main
        person = tax_unit.members
        taxable_income = person("ar_taxable_income_joint", period)
        total_main_rate_person = max_(ar_regular_income_tax(taxable_income, p), 0)
        total_main_rate = tax_unit.sum(total_main_rate_person)
        low_income_tax = add(tax_unit, period, ["ar_low_income_tax_joint"])

        # Compare after the Additional Tax Credit for Qualified Individuals,
        # which uses Line 28 net taxable income (regular taxable income on the
        # regular table vs AGI on the low-income table).
        reg_income = tax_unit.sum(taxable_income)
        low_income = max_(tax_unit.sum(person("ar_agi_joint", period)), 0)
        credit_reg = _ar_joint_additional_credit(
            tax_unit, period, parameters, reg_income
        )
        credit_low = _ar_joint_additional_credit(
            tax_unit, period, parameters, low_income
        )
        reg_after_credit = max_(total_main_rate - credit_reg, 0)
        low_after_credit = where(
            np.isfinite(low_income_tax),
            max_(low_income_tax - credit_low, 0),
            np.inf,
        )
        return np.isfinite(low_income_tax) & (reg_after_credit > low_after_credit)
