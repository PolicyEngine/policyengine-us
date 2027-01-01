from policyengine_us.model_api import *


def separate_spouse_amount(tax_unit, period, separate, amount):
    """Find the other return when both spouses head separate tax units."""
    person = tax_unit.members
    marital_unit = person.marital_unit
    separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
    linked = (
        separate_head
        & (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(separate_head) == 2)
    )
    reported = separate_head * tax_unit.project(amount)
    other = tax_unit.sum(linked * (marital_unit.sum(reported) - reported))
    return tax_unit.any(linked), other


class spouse_separate_adjusted_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Spouse's tax unit's adjusted gross income if they file separately"
    documentation = "When entering it for one tax unit, enter it for every separate filer in the simulation: anyone left out counts as zero."

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        own_agi = tax_unit("adjusted_gross_income", period)
        linked, spouse_agi = separate_spouse_amount(tax_unit, period, separate, own_agi)
        # Without the spouse's return, assume that both have the same AGI.
        return separate * where(linked, spouse_agi, own_agi)
