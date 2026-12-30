from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class is_medicaid_caretaker_of_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid parent or caretaker relative of a dependent child"
    documentation = (
        "Whether the person is a parent or other caretaker relative living "
        "with a child under the dependent child age limit, before any test "
        "of whether the child is deprived of parental support. The parent "
        "and caretaker relative group (42 CFR 435.110) and the medically "
        "needy parent group (42 CFR 435.310) each apply their own "
        "deprivation rule to this relationship. Nationwide, a dependent "
        "named as a parent by a qualifying child at home can be a caretaker "
        "even across tax units. The link is a proxy for primary care, "
        "which a tax return alone cannot establish. A named resident parent "
        "can report primary responsibility regardless of filing status."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.110",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1810-000-00/1810-020-00/1810-020-20/1810-020-20-10/",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1805-000-00/1805-030-00/1805-030-10/1805-030-10-25/",
    )

    def formula(person, period, parameters):
        is_dependent_child = person("is_medicaid_dependent_child", period)
        return cares_for_medicaid_child(person, period, is_dependent_child)


def cares_for_medicaid_child(person, period, is_dependent_child):
    """Apply the caretaker rule to children meeting the relevant group's criteria."""
    # 42 CFR 435.110 covers parents and other caretaker relatives who
    # live with a dependent child and assume primary responsibility for
    # the child's care. Tax-unit filer roles proxy that relationship:
    # 42 CFR 435.4 names claiming the child as a tax dependent as an
    # indicator of primary responsibility, though the caretaker "is not
    # required to" claim the child (also Missouri DSS § 1805.030.10.25).
    # The model assigns tax-unit dependency from living arrangements
    # rather than actual filing, so non-filer caretakers are captured;
    # without parent links, an unrelated filer who claims a
    # child is indistinguishable from a caretaker relative. That matches
    # the definition in states electing the 42 CFR 435.4 paragraph (3)
    # option to include any adult who lives with the child and assumes
    # primary responsibility for the child's care.
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    is_dependent = person("is_tax_unit_dependent", period)
    has_dependent_child_in_tax_unit = person.tax_unit.sum(is_dependent_child) > 0
    filer = is_head_or_spouse & ~is_dependent & has_dependent_child_in_tax_unit
    # A dependent needs a co-resident child's parent link, even when
    # inferred to be the tax-unit spouse.
    named_parent = linked_child_count(person, period, is_dependent_child) > 0
    default = filer | (is_dependent & named_parent)
    status = person("medicaid_primary_care_status", period)
    answers = status.possible_values
    stated = named_parent & (status != answers.NOT_STATED)
    if not stated.any():
        return default

    # 42 CFR 435.4 includes the caretaker's spouse living at home.
    # A negative answer concerns personal duties only. A blank must
    # not extend the filer proxy to a spouse on another return.
    responsible = stated & (status == answers.RESPONSIBLE)
    caretaker = responsible | (default & ~stated)
    couple = person.marital_unit
    home = person.household.reference_entity.members_entity_id
    together = (couple.nb_persons() == 2) & (couple.min(home) == couple.max(home))
    spouse = together & couple.any(caretaker) & (stated | couple.any(responsible))
    return caretaker | spouse
