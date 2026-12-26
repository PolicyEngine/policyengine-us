"""Filers whom the model marks as dependents on a New Mexico return."""

from policyengine_us.model_api import *


def filers_marked_as_dependents(tax_unit, period):
    """The return's filers among the members marked as dependents.

    The model takes heads and spouses from adults only, so it marks a minor
    who files their own return, and a spouse under 18, as dependents. An entry
    has to show who the filers are. Otherwise nobody is named here, and the
    return keeps the model's roles.

    Returns one value for each person, whether they are such a filer, and one
    for each tax unit, whether the state return is right once they count as
    filers in every New Mexico rule.
    """
    person = tax_unit.members
    filer = ~person("is_tax_unit_dependent", period)
    adult_filer = person("is_tax_unit_head_or_spouse", period)
    status = tax_unit("filing_status", period)
    joint = status == status.possible_values.JOINT
    separate = status == status.possible_values.SEPARATE

    # Start from the adults with a role, or else from the oldest member. A
    # spouse shares a two-person marital unit with that person on this return.
    has_adult = tax_unit.any(adult_filer)
    age = person("age", period)
    oldest = age == tax_unit.project(tax_unit.max(age))
    first = where(tax_unit.project(has_adult), adult_filer, oldest)
    marital_unit = person.marital_unit
    tax_unit_id = tax_unit.members_entity_id
    couple = (
        (marital_unit.nb_persons() == 2)
        & marital_unit.any(first)
        & (marital_unit.min(tax_unit_id) == marital_unit.max(tax_unit_id))
    )
    # A couple files a joint return. The model works out another status for two
    # spouses under 18 unless it is entered.
    any_couple = tax_unit.any(couple)
    two_filers = any_couple & (joint | ~(has_adult | separate))
    # Without that marital unit, another member of a joint return can be the
    # spouse or, in the year a spouse died, a dependent (IRS Publication 501:
    # "you can file a joint return for yourself and your deceased spouse").
    one_filer = (tax_unit.nb_persons() == 1) | (
        ~joint & ~any_couple & (tax_unit.sum(first) == 1)
    )
    named = where(
        tax_unit.project(two_filers), couple, first & tax_unit.project(one_filer)
    )
    no_filer = ~tax_unit.any(filer)
    spouse_missing = joint & (tax_unit.sum(filer) == 1)
    minor_spouse = tax_unit.project(spouse_missing) & person("is_child", period)
    named = named & ~filer & (tax_unit.project(no_filer) | minor_spouse)

    # Another separate return in the household can be the spouse's. Only a
    # shared marital unit settles that. The child income tax credit counts a
    # disabled minor as a child of their own return and doesn't pair them with
    # their spouse, so it isn't the lawful one where the couple has a child.
    separate_filer = tax_unit.project(separate) & (
        person("is_tax_unit_head", period) | named
    )
    spouses = (marital_unit.nb_persons() == 2) & (marital_unit.sum(separate_filer) == 2)
    unpaired = ~spouses & (person.household.sum(separate_filer) > 1)
    with_child = spouses & marital_unit.any(tax_unit.project(tax_unit.nb_persons() > 1))
    disabled = marital_unit.any(
        named & person("is_permanently_and_totally_disabled", period)
    )
    named = named & ~(separate_filer & (unpaired | (with_child & disabled)))

    # The rest of the return also reads the model's roles. It leaves the
    # income of these filers out of adjusted gross income unless that is
    # entered, works out the earned income credit without their earnings and
    # with them as children, and doesn't see that they are blind or that
    # another return can claim them, which changes the standard deduction.
    unseen = named & ~adult_filer
    claimable = tax_unit.any(
        unseen & person("claimable_as_dependent_on_another_return", period)
    )
    blind = tax_unit.any(unseen & person("is_blind", period))
    agi = tax_unit("adjusted_gross_income", period)
    agi_entered = has_input_for_period(
        tax_unit.simulation, "adjusted_gross_income", period
    )
    filers = tax_unit.sum(filer | named)
    settled = (
        agi_entered
        & (agi > tax_unit("eitc_agi_limit", period))
        & where(joint, filers == 2, (filers == 1) & ~separate)
        & ~claimable
        & ~blind
    )
    # A larger deduction must not lower a state tax that is already too low.
    # It can't where the standard deduction covers all income. On a return
    # without any filer, the missing credits only make the tax too high.
    untaxed = agi <= tax_unit("standard_deduction", period)
    usable = settled | untaxed | (no_filer & ~claimable)
    return named & tax_unit.project(usable), settled


def filers_not_children(tax_unit, period):
    """Filers marked as dependents whom no child credit may count as a child."""
    named, settled = filers_marked_as_dependents(tax_unit, period)
    only_filers = tax_unit.sum(named) == tax_unit("tax_unit_dependents", period)
    return named & tax_unit.project(settled | only_filers)
