from policyengine_us.model_api import *


class head_or_spouse_is_qualifying_child_of_another_taxpayer(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Head or spouse is another taxpayer's qualifying child"
    documentation = (
        "Whether the head or the spouse of this tax unit is a qualifying "
        "child of a taxpayer in another tax unit (IRC 32(c)(1)(B))."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-B",
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=16",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        qualifying_child = person("is_qualifying_child_of_another_taxpayer", period)
        return tax_unit.any(filer & qualifying_child)
