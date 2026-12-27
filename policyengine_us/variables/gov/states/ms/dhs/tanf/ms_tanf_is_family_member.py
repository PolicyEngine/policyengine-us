from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf.eligibility.ms_tanf_is_deprived_of_parental_support import (
    has_another_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
    unlinked_parent,
)

# An adult less than this many years older than a child can't be the parent. This
# infers a relationship from the ages and isn't law. The model's Missouri TANF
# rules use the same gap.
MINIMUM_YEARS_OLDER_THAN_CHILD = 12


class ms_tanf_is_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF family member"
    documentation = (
        "Whether the person belongs to the TANF family, before SSI and "
        "immigration status leave anyone out: the children under 18, their "
        "parents and, with no parent in the home, a caretaker relative. A person "
        "whom a child's parent_1_id or parent_2_id names belongs, related to the "
        "head or not, so name both parents if both live in the home. That doesn't "
        "hold for a child who has neither an eligible status nor SSI. If every "
        "child's ids name a parent in the home, other adults don't belong. "
        "Otherwise every relative of the head or spouse belongs, except an adult "
        "tax dependent who is less than 12 years older than each child without a "
        "named parent in the home. Such an adult can't be the parent. The model "
        "infers this from the ages; it isn't law. The adult belongs when no other "
        "adult relative is in the home, like a sister who raises a child. Normally "
        "a named parent's spouse, an adult with own_children_in_household whom "
        "no child's ids name and a pregnant adult count if related. "
        "The ids can name a stepparent, who isn't a legal parent. "
        "The manual leaves a stepparent out and counts only income above the "
        "stepparent's own need. The family includes the spouse, but the "
        "assistance unit can exclude a stepparent with no income to deem. "
        "If the ids bring in a "
        "parent who is marked as not related, and the hours of work end the claim "
        "of the couple's children, those children don't belong while another child "
        "still qualifies. Only the remaining children and their named parents "
        "belong, unless a child needs a caretaker because neither parent is "
        "identified at home. Pregnancy alone doesn't keep a parent in this case. "
        "If the ids leave open "
        "who the parents are, ms_tanf_case_is_unsettled is true, and every relative "
        "with an eligible status is in the case."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        # PDF pages 152, 192-193
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=192",
        # Children of both parents next to one parent's own child: PDF page 457
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=457",
        # Stepparents: PDF pages 263, 474-476
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=263",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=474",
    )

    def formula(person, period, parameters):
        year = period.this_year
        related = person("is_related_to_head_or_spouse", year)
        first, second = co_resident_parent_indices(person, year)
        under_18 = related & person("ms_tanf_meets_child_age_limit", period)
        # The ids can bring in a parent who is marked as not related. The hours of
        # work can then end the claim of the two parents' children. If another child
        # still qualifies, the case is that child's.
        parent_joins = ((first >= 0) & ~related[first]) | (
            (second >= 0) & ~related[second]
        )
        claim_ended = (
            under_18
            & parent_joins
            & ~person("ms_tanf_is_deprived_of_parental_support", period)
        )
        left_out = claim_ended & has_another_child(person, period, claim_ended)
        child = under_18 & ~left_out
        # A child is in the case, or would be without SSI (PDF page 192). A child
        # with neither an eligible status nor SSI isn't, and brings in no parent.
        can_qualify_parent = person("is_citizen_or_legal_immigrant", year) | person(
            "ms_tanf_receives_ssi", period
        )
        named_parent = linked_child_count(person, year, child & can_qualify_parent) > 0
        spouse = person("ssi_co_resident_spouse_index", year)
        parents_spouse = (spouse >= 0) & named_parent[spouse]
        # If the common children's claim ends, the remaining children determine
        # membership. Keep the caretaker test below for children without a link.
        separate_case = person.spm_unit.any(left_out)
        may_belong = (
            child
            | named_parent
            | (
                ~separate_case
                & (
                    parents_spouse
                    | unlinked_parent(person, year)
                    | person("is_pregnant", year)
                )
            )
        )
        # An adult dependent can be the parent of a child whose ids don't name
        # one here, unless the two are too close in age.
        unnamed_child = child & (first < 0) & (second < 0)
        age = person("age", year)
        youngest = person.spm_unit.min(where(unnamed_child, age, np.inf))
        too_young = person("is_tax_unit_dependent", year) & (
            age - youngest < MINIMUM_YEARS_OLDER_THAN_CHILD
        )
        # Without another adult relative, that adult raises the child.
        another_adult = person.spm_unit.any(related & ~under_18 & ~too_young)
        every_parent_named = ~person.spm_unit.any(unnamed_child)
        other_adult = (
            person.spm_unit.any(child)
            & ~may_belong
            & (every_parent_named | (too_young & another_adult))
        )
        return named_parent | (related & ~other_adult & ~left_out)
