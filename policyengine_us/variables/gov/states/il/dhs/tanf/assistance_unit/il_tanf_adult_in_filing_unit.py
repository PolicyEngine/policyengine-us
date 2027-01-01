from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


class il_tanf_adult_in_filing_unit(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Adult in the Illinois TANF filing unit before payment exclusions"
    documentation = (
        "Outside pregnancy-only cases, leave out a sibling past the child age "
        "limit when parent_1_id or parent_2_id links each eligible child to "
        "a parent shared with the sibling who meets payment requirements and "
        "is a filing adult in the same SPM unit. Keep the sibling if pregnant, "
        "if own_children_in_household is positive, or if anyone at home "
        "names the sibling as a parent. Apply the same safeguards to the "
        "sibling's spouse in the same SPM unit. Leave the spouse out too "
        "when a marital unit, joint return or spouse role identifies the "
        "couple. Ages alone do not establish a marriage. When every child "
        "names the same caretaker, leave out the caretaker's separately "
        "filing parent if the caretaker is their only linked child and "
        "own_children_in_household is zero or one. If that grandparent "
        "reports the caretaker there, a zero is an answer for the others too, "
        "and every other adult who files apart leaves. If not, only "
        "the grandparent's spouse leaves, identified by the same marriage "
        "entries. Keep an adult who is pregnant, married to the caretaker, "
        "named by a case child, sharing a tax unit with the caretaker or a "
        "case child, entered as is_parent when no child at home names them "
        "or their spouse, or reporting more children than name them or their spouse."
    )
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=13482",  # PM 04-01-02
        "https://www.dhs.state.il.us/page.aspx?item=13484",  # PM 04-01-02-a
        "https://www.dhs.state.il.us/page.aspx?item=13494",  # PM 04-01-04
        "https://www.dhs.state.il.us/page.aspx?item=13502",  # PM 04-01-06
        "https://www.dhs.state.il.us/page.aspx?item=13504",  # PM 04-01-07
        "https://www.dhs.state.il.us/page.aspx?item=13506",  # PM 04-01-07-a
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        child = person("il_tanf_eligible_child", period)
        # A pregnant foster child neither opens a pregnancy case nor joins one.
        excluded = person("il_tanf_excluded_foster_child", period)
        pregnant_adult = person("is_pregnant", period) & ~child & ~excluded
        # A child on SSI can still qualify the adults for a case.
        qualifying_child = child & person(
            "il_tanf_immigration_status_eligible_person", period
        )
        pregnancy_only = person.spm_unit.any(pregnant_adult) & ~person.spm_unit.any(
            qualifying_child
        )
        # Only the pregnant applicant and her co-resident spouse belong
        # in a pregnancy-only case, even if a parent claims her on a return.
        adult = person("is_tax_unit_head_or_spouse", period) & ~excluded
        limits = parameters(period).gov.states.il.dhs.tanf.age_threshold
        age = person("age_in_month", period)
        past_child_age = where(
            person("is_in_secondary_school", period),
            age > limits.student_dependent,
            age >= limits.minor_child,
        )
        linked_children = linked_child_count(person, period)
        own_children = person("own_children_in_household", period.this_year)
        no_own_child = (
            ~person("is_pregnant", period)
            & (own_children == 0)
            & (linked_children == 0)
        )
        grown_sibling = (
            adult & past_child_age & no_own_child & person.spm_unit.any(child)
        )
        first, second = co_resident_parent_indices(person, period)
        units = person.spm_unit.reference_entity.members_entity_id
        parent = adult & person("il_tanf_payment_eligible_requirements", period)
        caretaker = parent & past_child_age & person.spm_unit.any(qualifying_child)
        rows = np.arange(person.count)
        # Each child can share either qualifying parent with a half-sibling.
        for member in group_member_indices(person.spm_unit):
            caretaker &= (
                (member < 0)
                | ~child[member]
                | (first[member] == rows)
                | (second[member] == rows)
            )
            shared = np.zeros(person.count, dtype=bool)
            for index in (first, second):
                shared |= (
                    (index >= 0)
                    & (units[index] == units)
                    & parent[index]
                    & ((index == first[member]) | (index == second[member]))
                )
            grown_sibling &= (member < 0) | ~child[member] | shared
        # PM 04-01-02 and 04-01-04. A link from the adult caring for
        # every child does not make that adult's parent a caretaker.
        # Keep possible caretakers if there is another child or spouse link.
        parent_of_caretaker = np.zeros(person.count, dtype=bool)
        for index in (first, second):
            linked = (
                caretaker
                & (index >= 0)
                & (units[index] == units)
                & (age[index] > age)
                & (first[index] != rows)
                & (second[index] != rows)
            )
            parent_of_caretaker[index[linked]] = True
        couple = (person.marital_unit.nb_persons() == 2) & ~person.marital_unit(
            "is_couple_inferred_from_ages", period.this_year
        )
        # Both spouses may report a child who names only one of them.
        named_children = where(
            couple, person.marital_unit.max(linked_children), linked_children
        )
        # With no count or link, only an explicit entry can make is_parent true.
        marked_parent = person("is_parent", period.this_year) & (named_children == 0)
        apart = (
            adult
            & past_child_age
            & ~person("is_pregnant", period)
            & (own_children <= named_children)
            & ~marked_parent
            & (linked_child_count(person, period, child) == 0)
            & ~person.tax_unit.any(child)
            & ~person.tax_unit.any(caretaker)
            & ~person.marital_unit.any(caretaker)
        )
        grandparent = apart & (linked_children == 1) & parent_of_caretaker
        sibling_unit = person.marital_unit.max(where(grown_sibling, units, -1))
        siblings_spouse = adult & couple & (sibling_unit == units) & no_own_child
        grandparent_unit = person.marital_unit.max(where(grandparent, units, -1))
        # A grandparent who reports the caretaker shows that this home enters
        # own children, so a partner or grown stepchild has no case child.
        # Otherwise only a spouse without any child is sure to have none.
        grandparents_relative = apart & (
            person.spm_unit.any(grandparent & (own_children > 0))
            | (couple & (grandparent_unit == units) & no_own_child)
        )
        adult = where(
            pregnancy_only,
            person.marital_unit.any(pregnant_adult),
            adult
            & ~grown_sibling
            & ~siblings_spouse
            & ~grandparent
            & ~grandparents_relative,
        )
        return adult & ~excluded
