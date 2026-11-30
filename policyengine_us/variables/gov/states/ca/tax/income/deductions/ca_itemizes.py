from policyengine_us.model_api import *


class ca_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Itemizes deductions on the California return"
    defined_for = StateCode.CA
    definition_period = YEAR
    reference = "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html"

    def formula(tax_unit, period, parameters):
        itemized = tax_unit("ca_itemized_deductions", period)
        standard = tax_unit("ca_standard_deduction", period)
        # The input describes the California return, which can be separate
        # whatever the federal status: registered domestic partners file apart
        # federally, and the military and nonresident-spouse exceptions allow
        # separate California returns after a joint federal one.
        spouse_itemizes = tax_unit("ca_separate_filer_itemizes", period)
        return spouse_itemizes | (itemized > standard)
