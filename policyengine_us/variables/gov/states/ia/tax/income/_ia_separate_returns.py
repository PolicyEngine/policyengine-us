from policyengine_us.model_api import StateCode, where


def ia_separate_return_heads(tax_unit, period):
    person = tax_unit.members
    filing_status = tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    separate_head = (
        tax_unit.project(separate)
        & person("is_tax_unit_head", period)
        & (person.household("state_code", period) == StateCode.IA)
    )
    marital_unit = person.marital_unit
    tax_unit_id = tax_unit.members_entity_id
    # Pair the two heads of separate Iowa returns in the same marital unit.
    return (
        separate_head
        & (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(separate_head) == 2)
        & (marital_unit.min(tax_unit_id) != marital_unit.max(tax_unit_id))
    )


def ia_separate_return_total(tax_unit, paired_heads, amount):
    combined = tax_unit.members.marital_unit.sum(
        where(paired_heads, tax_unit.project(amount), 0)
    )
    return where(
        tax_unit.any(paired_heads),
        tax_unit.sum(where(paired_heads, combined, 0)),
        amount,
    )
