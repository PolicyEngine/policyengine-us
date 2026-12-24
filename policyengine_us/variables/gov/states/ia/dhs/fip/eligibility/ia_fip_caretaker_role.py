from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._family import (
    is_or_is_married_to,
    lives_with_another,
    names_parent,
    sum_of_own_children,
)
from policyengine_us.variables.gov.states.ia.dhs.fip.eligibility.ia_fip_reported_caretaker_role import (
    IAFIPCaretakerRole,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class ia_fip_caretaker_role(Variable):
    value_type = Enum
    entity = Person
    possible_values = IAFIPCaretakerRole
    default_value = IAFIPCaretakerRole.NONE
    label = "Iowa FIP caretaker's relationship and participation"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31",
        "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1",
    )
    documentation = (
        "Uses ia_fip_reported_caretaker_role when supplied. Otherwise a "
        "co-resident whom an eligible child's parent ids name is a parent, "
        "that parent's spouse whom no eligible child's ids name is a "
        "stepparent, and the head of a tax unit and the head's spouse are "
        "presumed to be the parents of another eligible person in it who has "
        "no parent ids, even when they are minors themselves. The shared tax "
        "unit roles treat a second adult aged 19 or over as the spouse, so "
        "supply parent ids when that adult is the head's own child or parent. "
        "Supply them too for an unmarried parent in another tax unit."
    )

    def formula(person, period, parameters):
        year = period.this_year
        # A caretaker needs a child of their own who can qualify the family.
        child = person("ia_fip_is_child", period) & person(
            "ia_fip_immigration_status_eligible_person", period
        )
        linked_parent = sum_of_own_children(person, period, child) > 0

        # The child must share both the tax unit and the SPM unit. A minor can head
        # the unit and be the parent of a baby in it. A tax unit of minors has no
        # head, so its oldest member stands in. The spouse may file separately.
        unlinked_child = child & ~has_parent_ids(person, year)
        filer = person("is_tax_unit_head_or_spouse", year)
        oldest = person.get_rank(person.tax_unit, -person("age", year)) == 0
        head = filer | (oldest & ~person.tax_unit.any(filer))
        presumed_parent = is_or_is_married_to(
            person,
            head
            & (~has_parent_ids(person, year) | person("is_parent", year))
            & lives_with_another(person, unlinked_child),
        )
        # Without marital units, the shared tax unit roles can pair an adult with
        # their own parent or child. The parent ids show that they aren't spouses.
        own_relative = names_parent(person, period, linked_parent) | (
            sum_of_own_children(person, period, linked_parent) > 0
        )
        stepparent = ~own_relative & (
            is_or_is_married_to(person, linked_parent)
            | (filer & lives_with_another(person, linked_parent & filer))
        )
        reported = person("ia_fip_reported_caretaker_role", period)
        r = IAFIPCaretakerRole
        derived = select(
            [linked_parent | presumed_parent, stepparent],
            [r.PARENT, r.STEPPARENT],
            default=r.NONE,
        )
        return where(reported == r.NOT_REPORTED, derived, reported.decode())
