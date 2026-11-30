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
        # The input describes the California return. Registered domestic
        # partners file apart federally and can file separately for California.
        # A joint federal return is modeled as a joint California return.
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        spouse_itemizes = tax_unit("ca_separate_filer_itemizes", period) & ~joint
        return spouse_itemizes | (itemized > standard)
