from policyengine_us.model_api import *


class filer_lives_with_spouse(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Filer lived with their spouse during the year"
    reference = (
        "https://www.irs.gov/pub/irs-pdf/p915.pdf#page=17",
        "https://www.irs.gov/pub/irs-pdf/p590a.pdf#page=42",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # Separate returns have two heads in the same marital unit.
        # A dependent paired with their own filer is not a spouse.
        paired_heads = (
            (person.marital_unit.nb_persons() == 2)
            & person("is_tax_unit_head", period)
            & spouse(person, period, "is_tax_unit_head")
            & ~person("is_separated", period)
        )
        return tax_unit("cohabitating_spouses", period) | tax_unit.any(paired_heads)
