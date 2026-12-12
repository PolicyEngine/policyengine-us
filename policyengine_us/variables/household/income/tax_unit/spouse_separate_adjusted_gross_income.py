from policyengine_us.model_api import *
from policyengine_us.tools.sparse_overrides import with_reported_value


class spouse_separate_adjusted_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Spouse's tax unit's adjusted gross income if they file separately"

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE

        own_agi = tax_unit("adjusted_gross_income", period)
        person = tax_unit.members
        head = person("is_tax_unit_head", period)
        marital_unit = person.marital_unit
        # Two return heads in the same two-person marital unit file separately.
        linked_head = (
            head & (marital_unit.nb_persons() == 2) & (marital_unit.sum(head) == 2)
        )
        head_agi = where(head, tax_unit.project(own_agi).astype(np.float64), 0)
        other_agi = marital_unit.sum(head_agi) - head_agi
        spouse_agi = tax_unit.sum(where(linked_head, other_agi, 0))
        # Preserve the existing estimate when the spouse's return is unavailable.
        calculated = where(
            separate, where(tax_unit.any(linked_head), spouse_agi, own_agi), 0
        )
        return with_reported_value(
            tax_unit, period, "spouse_separate_adjusted_gross_income", calculated
        )
