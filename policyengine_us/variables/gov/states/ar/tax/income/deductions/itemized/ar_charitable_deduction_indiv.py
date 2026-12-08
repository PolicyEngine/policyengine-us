from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.deductions.itemized.ar_charitable_deduction_joint import (
    compute_ar_charitable_deduction,
)


class ar_charitable_deduction_indiv(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arkansas charitable deduction before separate-filer proration"
    unit = USD
    definition_period = YEAR
    reference = "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2019R%2FPublic%2FACT870.pdf#page=2"
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        return tax_unit("charitable_deduction_before_floor", period)

    def formula_2026(tax_unit, period, parameters):
        return compute_ar_charitable_deduction(
            tax_unit, period, parameters, "ar_agi_indiv"
        )
