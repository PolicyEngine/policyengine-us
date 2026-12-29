from policyengine_us.model_api import *


class self_employment_tax_against_restricted_credits(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Self-employment tax that the restricted tax credits can cancel"
    unit = USD
    documentation = (
        "The filer's self-employment tax, and the spouse's on a joint return. "
        "A spouse who files separately owes their own."
    )
    reference = "https://public-inspection.federalregister.gov/2026-26208.pdf#page=6"

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        tax = person("self_employment_tax", period)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        joint = tax_unit("tax_unit_is_joint", period)
        return tax_unit.sum(head * tax) + joint * tax_unit.sum(spouse * tax)
