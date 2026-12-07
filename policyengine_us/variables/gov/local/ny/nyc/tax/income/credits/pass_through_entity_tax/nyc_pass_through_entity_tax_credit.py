from policyengine_us.model_api import *


class nyc_pass_through_entity_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York City pass-through entity tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # N.Y. Tax Law § 1310(g)
        "https://www.nysenate.gov/legislation/laws/TAX/1310",
        "https://www.nysenate.gov/legislation/laws/TAX/870",
        # 2025 Form IT-653, Schedule A column D and line 2
        "https://www.tax.ny.gov/pdf/2025/inc/it653_2025_fill_in.pdf",
        "https://www.tax.ny.gov/pdf/2025/inc/it653i_2025.pdf",
    )
    defined_for = "in_nyc"

    def formula(tax_unit, period, parameters):
        # Dependents claim their own direct shares on their own returns.
        return tax_unit_non_dep_add(
            tax_unit, period, ["nyc_pass_through_entity_tax_direct_share"]
        )
