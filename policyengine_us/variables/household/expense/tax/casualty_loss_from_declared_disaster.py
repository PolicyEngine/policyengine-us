from policyengine_us.model_api import *


class casualty_loss_from_declared_disaster(Variable):
    value_type = float
    entity = Person
    label = "Casualty loss from a declared disaster"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "The part of casualty_loss that a federally declared disaster caused "
        "or, from 2026, a State declared disaster. Enter 0 if no part did. The "
        "default -1 means not stated. From 2018 the federal deduction counts "
        "nothing for a person who does not state it. Alabama from 2018 and "
        "Hawaii from 2026 then count the whole casualty_loss."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/165#h_5"


def loss_from_declared_disaster(person, period, count_if_not_stated):
    """Each person's casualty loss from declared disasters.

    Somebody who does not state that part counts with the whole loss if
    ``count_if_not_stated`` is true, and with nothing otherwise.
    """
    loss = person("casualty_loss", period)
    stated = person("casualty_loss_from_declared_disaster", period)
    not_stated = loss if count_if_not_stated else 0 * loss
    return where(stated < 0, not_stated, min_(stated, loss))


def filers_loss_from_declared_disaster(tax_unit, period, count_if_not_stated):
    """The filers' casualty losses from declared disasters, added up.

    A dependent's loss belongs on the dependent's own return, as in
    ``tax_unit_non_dep_add``.
    """
    person = tax_unit.members
    disaster = loss_from_declared_disaster(person, period, count_if_not_stated)
    return tax_unit.sum(disaster * on_federal_return(person, period))
