from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._family import (
    names_parent,
    sum_of_own_children,
    younger_at_home,
)


class ia_fip_is_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Iowa FIP dependent-child age and relationship requirements"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1",
        # PDF pages 30-31
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=30",
        # PDF pages 158-159
        "https://hhs.iowa.gov/media/3968/download#page=158",
    )
    documentation = (
        "is_related_to_head_or_spouse follows the federal credits, which leave "
        "out cousins. For a child whom it calls unrelated, a caretaker reported "
        "in ia_fip_reported_caretaker_role or a parent at home whom the child's "
        "parent ids name shows the relationship. If another child at home is "
        "related, only a half-sibling joins this way, because the caretaker or "
        "parent may belong to the other child's family. A half-sibling of a barred "
        "child stays out if the related children who can get the grant name no "
        "parent at home, because they may be another family. A reported role shows "
        "nothing either when two or more children are entered as unrelated, "
        "because it doesn't say which of them it covers, or when someone younger "
        "than the caretaker lives there who is no longer a child for this "
        "program, such as a grandchild of 18. The role may be left from when that "
        "person was one. In these homes, and "
        "when only some of the children are the caretaker's relatives, set "
        "is_related_to_head_or_spouse to true for the caretaker's relatives."
    )

    def formula(person, period, parameters):
        age = person("ia_fip_age_at_month_start", period)
        married = (
            (person.marital_unit.nb_persons() > 1)
            | person("is_tax_unit_spouse", period.this_year)
            | person("is_separated", period.this_year)
        )
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("ia_fip_is_full_time_secondary_student", period)
        expects_to_finish = person(
            "ia_fip_expects_to_complete_school_before_19", period
        )
        qualifies = (
            ~married
            # An unborn child is not a member of the family.
            & (age >= 0)
            & (
                (age < p.non_student)
                | ((age < p.student) & student & expects_to_finish)
            )
        )
        related = person("is_related_to_head_or_spouse", period.this_year)
        reported = person("ia_fip_reported_caretaker_role", period)
        r = reported.possible_values
        caretaker = (reported != r.NOT_REPORTED) & (reported != r.NONE)
        related_child = (
            related
            & qualifies
            & ~caretaker
            & ~person("is_tax_unit_head_or_spouse", period.this_year)
        )
        # The parents of a related child bring in that child's half-siblings. A barred
        # child can't do that beside children who can get the grant and name no parent
        # at home. They may be nieces of the caretaker, another family that would lose
        # its grant to the income or the place of the half-sibling's parent.
        anyone = np.ones(person.count, dtype=bool)
        eligible_child = related_child & person(
            "ia_fip_immigration_status_eligible_person", period
        )
        perhaps_nieces = person.spm_unit.any(eligible_child) & ~person.spm_unit.any(
            eligible_child & names_parent(person, period, anyone)
        )
        its_parent = ~perhaps_nieces & (
            sum_of_own_children(person, period, related_child) > 0
        )
        # The head isn't the parent of a child whom the input calls unrelated to
        # them, so that role belongs to another child.
        parent_of_other_child = (reported == r.PARENT) & person(
            "is_tax_unit_head", period.this_year
        )
        others = person.spm_unit.sum(caretaker) - person.tax_unit.sum(
            parent_of_other_child
        )
        # The role may be left from someone at home who used to be a child here.
        no_longer_child = ~qualifies & younger_at_home(person, period, caretaker)
        # With two or more such children, the role doesn't say which of them it covers.
        only_one = person.spm_unit.sum(qualifies & ~related & ~caretaker) == 1
        role_shows_it = (
            (others > caretaker) & only_one & ~person.spm_unit.any(no_longer_child)
        )
        relative_at_home = where(
            person.spm_unit.any(related_child),
            names_parent(person, period, its_parent),
            role_shows_it | names_parent(person, period, anyone),
        )
        return qualifies & (related | relative_at_home)
