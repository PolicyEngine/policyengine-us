from policyengine_us.model_api import *


class ky_family_size_tax_credit_family_size(Variable):
    value_type = int
    entity = TaxUnit
    label = "Kentucky family size tax credit family size"
    documentation = (
        "The filer, a spouse, and the qualifying dependent children, before "
        "the cap of four people."
    )
    definition_period = YEAR
    reference = "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=49188"
    defined_for = StateCode.KY

    def formula(tax_unit, period, parameters):
        # KRS 141.066(1)(e) sets the family size from the filer, a spouse
        # and "qualifying dependent children", which (1)(b) defines as
        # qualifying children under IRC 152(c). Other dependents, such as a
        # 19-year-old who is not a student, do not count.
        head_spouse_count = tax_unit("head_spouse_count", period)
        qualifying_children = add(tax_unit, period, ["is_eitc_qualifying_child"])
        return head_spouse_count + qualifying_children
