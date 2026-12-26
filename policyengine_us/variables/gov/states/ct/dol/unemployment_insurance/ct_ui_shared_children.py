from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    tax_unit_parent_indices,
)


class ct_ui_shared_children(Variable):
    documentation = """
    Children either filer can count under § 31-234. A child designated
    to one filer stays with that filer. Assuming simultaneous starts and
    the head claiming first, only shared children pass to the spouse after
    the head's last paid week. Less overlap could allow more payments.
    """

    value_type = int
    entity = Person
    label = "Connecticut UI children shared by the filers"
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        head_or_spouse = person("is_tax_unit_head", period) | person(
            "is_tax_unit_spouse", period
        )
        age = person("age", period)
        # § 31-234 counts the claimant's "children or stepchildren", and
        # Vaccarella v. Fusari reads "children" to include those to whom the
        # claimant stands in loco parentis, whatever their parent ids name.
        in_loco_parentis_id = person("ct_ui_in_loco_parentis_claimant_id", period)
        person_id = person("person_id", period)
        # Parent ids name natural, adoptive and step parents, and 0 means
        # unknown, so an id that names the head or spouse marks a child or
        # stepchild of the couple.
        first, second = tax_unit_parent_indices(person, period)
        names_filer = np.where(first >= 0, head_or_spouse[first], False) | np.where(
            second >= 0, head_or_spouse[second], False
        )
        # Two different ids that name neither filer identify both parents. A
        # second id that repeats the first names no second parent.
        parent_1 = person("parent_1_id", period)
        parent_2 = person("parent_2_id", period)
        both_parents_known = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
        # A dependent who carries a parent id of the head or spouse shares
        # that parent, wherever the parent lives, so is a filer's sibling or
        # half-sibling.
        shares_filer_parent = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(tax_unit):
            safe = np.maximum(member, 0)
            filer = (member >= 0) & head_or_spouse[safe]
            for own_id in (parent_1, parent_2):
                shares_filer_parent |= (
                    filer
                    & (own_id != 0)
                    & ((own_id == parent_1[safe]) | (own_id == parent_2[safe]))
                )
        # An id that names a tax-unit member other than the head or spouse
        # places the dependent's parent in the unit: a filer's child makes it
        # the filers' grandchild, a filer's sibling a niece or nephew. Such a
        # dependent is not inferred to be a filer's child; it counts only
        # through an id that names the head or spouse, or a designation.
        names_nonfiler_member = np.where(
            first >= 0, ~head_or_spouse[first], False
        ) | np.where(second >= 0, ~head_or_spouse[second], False)
        # With one id or none, no parent shared with a filer and no parent who
        # is another tax-unit member, a dependent younger than the older filer
        # and not marked as a filer's parent or grandparent stands in for a
        # child.
        filer_age = tax_unit.max(where(head_or_spouse, age, 0))
        unlinked_child = (
            ~both_parents_known
            & ~shares_filer_parent
            & ~names_nonfiler_member
            & (age < filer_age)
            & ~person("is_parent_of_filer_or_spouse", period)
            & ~person("is_grandparent_of_filer_or_spouse", period)
        )
        is_dependent = person("is_tax_unit_dependent", period)
        age_eligible = child_age_eligible(person, period, p)
        # A designation that names the head or spouse takes the child out of
        # the shared count and, if the child qualifies, credits it to that
        # person alone, so the other spouse never counts it. A designation
        # that names anyone else credits no one and leaves the child to the
        # parent ids.
        designation_names_filer = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(tax_unit):
            safe = np.maximum(member, 0)
            designation_names_filer |= (
                (member >= 0)
                & (in_loco_parentis_id == person_id[safe])
                & head_or_spouse[safe]
            )
        claimant_child = (
            is_dependent & (names_filer | unlinked_child) & ~designation_names_filer
        )
        return tax_unit.sum(claimant_child & age_eligible)


def child_age_eligible(person, period, p):
    age = person("age", period)
    disabled = person("is_disabled", period)
    student = person("is_full_time_student", period)
    return (
        (age < p.age_limit.child) | ((age < p.age_limit.student) & student) | disabled
    )
