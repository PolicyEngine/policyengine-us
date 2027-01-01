from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.loss_ald_person import (
    BUSINESS_INCOME_SOURCES,
)


def available_ca_loss(tax_unit, period, parameters):
    # The same suspension applies before the regular and AMT limits.
    person = tax_unit.members
    balance = max_(0, person("ca_net_operating_loss_carryforward", period))
    filers = person("is_tax_unit_head_or_spouse", period)
    loss = tax_unit.sum(balance * filers)
    in_state = tax_unit.household("state_code", period) == StateCode.CA
    loss = where(in_state, loss, 0)
    if not loss.any():
        return loss
    p = parameters(period).gov.states.ca.tax.income.net_operating_loss
    if not p.suspension_applies:
        return loss
    business = tax_unit.sum(filers * add(person, period, BUSINESS_INCOME_SOURCES))
    modified_agi = tax_unit("ca_federal_agi", period)
    suspended = (business >= p.suspension_income) & (
        modified_agi >= p.suspension_income
    )
    return where(suspended, 0, loss)


class ca_net_operating_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "California net operating loss deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://www.ftb.ca.gov/forms/2025/2025-3805v-instructions.html"

    def formula(tax_unit, period, parameters):
        loss = available_ca_loss(tax_unit, period, parameters)
        if not loss.any():
            return loss
        branch = get_override_branch(
            tax_unit.simulation,
            "ca_before_net_operating_loss",
            period,
            {"ca_net_operating_loss_deduction": np.zeros(tax_unit.count)},
        )
        # FTB 3805V Part II restores the capital loss before flooring income.
        modified_income = (
            branch.calculate("ca_agi", period)
            - branch.calculate("ca_deductions", period)
            + branch.calculate("limited_capital_loss", period)
        )
        return min_(loss, max_(0, modified_income))
