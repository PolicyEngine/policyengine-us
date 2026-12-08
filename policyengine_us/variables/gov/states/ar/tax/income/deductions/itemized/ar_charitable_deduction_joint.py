from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_before_floor_given_contribution_base,
)


def compute_ar_charitable_deduction(tax_unit, period, parameters, agi_variable):
    p = parameters(period).gov.states.ar.tax.income.deductions.itemized.charity.ceiling
    return charitable_deduction_before_floor_given_contribution_base(
        tax_unit,
        period,
        parameters,
        # The ceilings apply to a nonnegative contribution base: a net loss
        # leaves no room for a deduction, not a negative one.
        max_(0, add(tax_unit, period, [agi_variable])),
        ceiling_all=p.all,
        non_50_pct_cash_add_back=p.non_50_pct_cash_add_back,
    )


class ar_charitable_deduction_joint(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arkansas charitable deduction when filing jointly"
    unit = USD
    definition_period = YEAR
    reference = "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2019R%2FPublic%2FACT870.pdf#page=2"
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        return tax_unit("charitable_deduction_before_floor", period)

    def formula_2026(tax_unit, period, parameters):
        return compute_ar_charitable_deduction(
            tax_unit, period, parameters, "ar_agi_joint"
        )
