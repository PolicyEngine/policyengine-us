from policyengine_us.model_api import *
from policyengine_us.tools.itemization_inputs import apply_partial_input
from policyengine_us.tools.state_itemization import state_itemization_uses_itemized


class ms_tax_unit_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Whether the tax unit in Mississippi itemizes the deductions when married filing separately"
    definition_period = YEAR
    defined_for = StateCode.MS

    def formula(tax_unit, period, parameters):
        itemized_ded = add(tax_unit, period, ["ms_itemized_deductions_indiv"])
        standard_ded = add(tax_unit, period, ["ms_standard_deduction_indiv"])
        method = tax_unit("state_deduction_method", period)
        return apply_partial_input(
            tax_unit,
            period,
            "ms_tax_unit_itemizes",
            state_itemization_uses_itemized(method, itemized_ded > standard_ded),
        )
