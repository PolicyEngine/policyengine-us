from policyengine_us.model_api import *


class spouse_separate_adjusted_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Spouse's tax unit's adjusted gross income if they file separately"

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        own_agi = tax_unit("adjusted_gross_income", period)
        # Two spouses who each head a separate return share a marital unit with
        # no one else. Read the other spouse's return through it.
        person = tax_unit.members
        marital_unit = person.marital_unit
        head = person("is_tax_unit_head", period)
        separate_head = head & tax_unit.project(separate)
        linked = (
            separate_head
            & (marital_unit.nb_persons() == 2)
            & (marital_unit.sum(separate_head) == 2)
        )
        head_agi = head * person.tax_unit("adjusted_gross_income", period)
        spouse_agi = tax_unit.sum(linked * (marital_unit.sum(head_agi) - head_agi))
        # Without the spouse's return, assume that both have the same AGI.
        return separate * where(tax_unit.any(linked), spouse_agi, own_agi)
