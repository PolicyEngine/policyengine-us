from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_before_floor_given_contribution_base,
)


class ma_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Massachusetts charitable contribution deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.mass.gov/info-details/mass-general-laws-c62-ss-1",
        "https://www.mass.gov/info-details/mass-general-laws-c62-ss-3",
        "https://www.mass.gov/regulations/830-CMR-6232-charitable-contribution-deduction",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        return tax_unit("charitable_deduction_before_floor", period)

    def formula_2026(tax_unit, period, parameters):
        p = parameters(period).gov.states.ma.tax.income.deductions.charity.ceiling
        return charitable_deduction_before_floor_given_contribution_base(
            tax_unit,
            period,
            parameters,
            tax_unit("positive_agi", period),
            cash_50_variable="charitable_cash_donations_50_pct_after_state_credits",
            ceiling_all=p.all,
            non_50_pct_cash_add_back=p.non_50_pct_cash_add_back,
        )
