from policyengine_us.model_api import *


class ny_pass_through_entity_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York State pass-through entity tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # N.Y. Tax Law § 606(kkk)
        "https://www.nysenate.gov/legislation/laws/TAX/606",
        "https://www.nysenate.gov/legislation/laws/TAX/863",
        # 2025 Form IT-653, Schedule A column C and line 1
        "https://www.tax.ny.gov/pdf/2025/inc/it653_2025_fill_in.pdf",
        "https://www.tax.ny.gov/pdf/2025/inc/it653i_2025.pdf",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.credits.pass_through_entity_tax
        # Dependents claim their own direct shares on their own returns.
        direct_shares = tax_unit_non_dep_add(
            tax_unit, period, ["ny_pass_through_entity_tax_direct_share"]
        )
        # IT-653-I: tax years beginning on or after January 1, 2021.
        return where(p.in_effect, direct_shares, 0)
