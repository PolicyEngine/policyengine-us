from policyengine_us.model_api import StateCode, where


def ia_files_separate_return(tax_unit, period, parameters):
    filing_status = tax_unit("filing_status", period)
    income = parameters(period).gov.states.ia.tax.income
    return (filing_status == filing_status.possible_values.SEPARATE) & (
        not income.married_filing_separately_on_same_return.availability
    )


def ia_separate_return_heads(tax_unit, period, parameters):
    person = tax_unit.members
    separate = ia_files_separate_return(tax_unit, period, parameters)
    separate_head = tax_unit.project(separate) & person("is_tax_unit_head", period)
    in_iowa = person.household("state_code", period) == StateCode.IA
    marital_unit = person.marital_unit
    tax_unit_id = tax_unit.members_entity_id
    # Count both spouses' all-source income when either return is in Iowa.
    return (
        separate_head
        & (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(separate_head) == 2)
        & (marital_unit.sum(separate_head & in_iowa) > 0)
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


def ia_separate_return_nol_election(tax_unit, period, paired_heads):
    carries_loss = tax_unit("ia_elects_to_carry_net_operating_loss", period)
    return ia_separate_return_total(tax_unit, paired_heads, carries_loss) > 0
