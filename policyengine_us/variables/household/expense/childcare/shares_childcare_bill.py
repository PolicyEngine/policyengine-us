from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)


class shares_childcare_bill(Variable):
    value_type = bool
    entity = Person
    label = "Takes a share of the SPM unit's child care bill"
    definition_period = YEAR
    documentation = (
        "Whether pre_subsidy_childcare_expenses gives this person an equal "
        "share of spm_unit_pre_subsidy_childcare_expenses. Children under 18 "
        "share the bill. From 1992, in a unit with no one under 18, the bill "
        "belongs to the members whom federal rules let a state's child care "
        "subsidy cover up to their 19th birthday: those who cannot care for "
        "themselves or are under court supervision, and who live with a parent "
        "or someone acting as one. "
        "The model assumes that anyone aged 19 or older in the unit acts as "
        "that parent, including an older sibling or a disabled adult. It "
        "leaves out the person's spouse or unmarried partner, and anyone with "
        "is_incapable_of_self_care when the parent ids of everyone in care "
        "name someone else. A shared marital unit shows a spouse, and "
        "is_household_spouse or is_unmarried_partner_of_household_head links "
        "that person to the household head. When no one is entered as the "
        "head, the model assumes that the person and one adult are that "
        "couple. A spouse also shows in "
        "cohabitating_spouses on two tax units, when only those two adults "
        "report it and neither is in a marital unit with someone else. When "
        "marital units are left out, the model pairs a married couple on one "
        "return or on two separate returns. is_married alone could mean a "
        "parent whose spouse lives elsewhere, so it does not count across tax "
        "units. "
        "State programs read different inputs for those who cannot care for "
        "themselves, so is_disabled, is_incapable_of_self_care and "
        "has_developmental_delay each count. "
        "This says whose care the bill pays for, not which program covers "
        "that person. It doesn't read entered charges: a formula that splits "
        "a bill itself must also leave out anyone with an entered charge, "
        "including 0 for free care."
    )
    reference = "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.20#p-98.20(a)(1)(ii)"

    def formula(person, period, parameters):
        return person("is_child", period)

    # The federal option for older children began on June 6, 1991 (56 FR 26194),
    # so 1992 is the first full year to apply it.
    def formula_1992(person, period, parameters):
        return default_childcare_bill_shares(person, period, parameters)


def default_childcare_bill_shares(person, period, parameters):
    """Who shares the bill when no one assigns it to specific people."""
    is_child = person("is_child", period)
    # When only some people supply is_child, Core gives the others False,
    # so a unit with someone under 18 can have no one marked a child.
    unit_has_minor = person.spm_unit.any(is_child | (person("age", period) < 18))
    older_child = older_child_shares_bill(person, period, parameters)
    return where(unit_has_minor, is_child, older_child)


def older_child_shares_bill(person, period, parameters):
    """Whether someone under 19 who needs care lives with a parent or caretaker."""
    age_limit = parameters(period).gov.hhs.ccdf.older_child_age_limit
    spm_unit = person.spm_unit
    age = person("age", period)
    needs_care = (
        person("is_disabled", period)
        | person("is_incapable_of_self_care", period)
        | person("has_developmental_delay", period)
        | person("is_under_court_supervision", period)
    )
    older_child = (age < age_limit) & needs_care
    # 98.20(a)(3): the child lives with a parent, which 98.2 defines to
    # include a guardian or someone else acting as one. Someone who can't
    # care for themselves can be a parent but can't act as one, so leave
    # them out when every older child's parent ids name someone else.
    may_be_parent = (linked_child_count(person, period, older_child) > 0) | (
        spm_unit.any(older_child & ~has_parent_ids(person, period))
    )
    is_caretaker = (age >= age_limit) & (
        ~person("is_incapable_of_self_care", period) | may_be_parent
    )
    # A spouse isn't a parent. An older child is under the age limit, so
    # any caretaker in their two-person marital unit is their spouse.
    marital_unit = person.marital_unit
    spm_unit_id = spm_unit.reference_entity.members_entity_id
    is_couple_in_unit = (marital_unit.nb_persons() == 2) & (
        marital_unit.min(spm_unit_id) == marital_unit.max(spm_unit_id)
    )
    # Spouses in separate tax units can each have a marital unit of their
    # own. Two such adults are a couple if both report a cohabiting spouse.
    tax_unit_id = person.tax_unit.reference_entity.members_entity_id
    reports_spouse = (
        (age >= 18)
        & (marital_unit.nb_persons() == 1)
        & person.tax_unit("cohabitating_spouses", period)
    )
    highest_tax_unit_id = spm_unit.max(where(reports_spouse, tax_unit_id, -1))
    is_couple_filing_apart = (
        reports_spouse
        & (spm_unit.sum(reports_spouse) == 2)
        & (spm_unit.sum(reports_spouse & (tax_unit_id == highest_tax_unit_id)) == 1)
    )
    # The inputs also link a spouse or unmarried partner to the household
    # head. When no one is entered as the head, anyone could be it.
    is_head = person("is_household_head", period)
    may_be_head = is_head | ~person.household.any(is_head)
    is_partner = person("is_household_spouse", period) | person(
        "is_unmarried_partner_of_household_head", period
    )
    has_caretaker_partner = select(
        [is_couple_in_unit, is_couple_filing_apart, is_partner, may_be_head],
        [
            marital_unit.any(is_caretaker),
            spm_unit.any(is_caretaker & reports_spouse),
            spm_unit.any(is_caretaker & may_be_head),
            spm_unit.any(is_caretaker & is_partner),
        ],
        default=False,
    )
    has_caretaker = spm_unit.sum(is_caretaker) > has_caretaker_partner
    return older_child & has_caretaker
