from policyengine_us.model_api import *


class ca_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Itemizes deductions on the California return"
    defined_for = StateCode.CA
    definition_period = YEAR
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17073.5",
        "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html",
    )

    def formula(tax_unit, period, parameters):
        itemized = tax_unit("ca_itemized_deductions", period)
        standard = tax_unit("ca_standard_deduction", period)
        filing_status = tax_unit("ca_filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        entry = tax_unit("ca_separate_return", period)
        methods = entry.possible_values
        return select(
            [
                separate & (entry == methods.PARTNER_ITEMIZES),
                separate & (entry == methods.PARTNER_TAKES_STANDARD),
            ],
            [True, False],
            default=itemized > standard,
        )
