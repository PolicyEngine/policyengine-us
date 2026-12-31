from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
    dc_tanf_parent_entries,
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
)


class dc_tanf_countable_disability_benefits(Variable):
    value_type = float
    entity = Person
    label = "Disability benefits counted by DC Temporary Assistance for Needy Families (TANF) and General Assistance for Children (GAC)"
    documentation = (
        "The part of disability_benefits that counts as unearned income. TANF "
        "counts it for the children, their parents, and a pregnant person "
        "without children at home, but not for anyone on SSI. It counts nothing "
        "if the home may hold two assistance units. Parent ids for every child, "
        "or own_children_in_household for every adult, show who the parents are. "
        "Without them, an adult who claims the children is taken for a parent. "
        "General Assistance for Children counts the child's own benefits if no "
        "other unrelated child lives in the home."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(4)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15",
        # Part IV, Sections 1.3 (Mandatory Group Members) and 1.10 (Groups With No
        # Children).
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=92",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=103",
        # Part VI, Section 4.10 (Disability Benefits).
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=261",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        # The model pays a home as one unit, whoever is in it by law. Benefits of
        # somebody outside the unit, or of one unit out of two, would come off
        # another family's payment. So they count only if the entries show one
        # unit with the person in it.
        benefits = person("disability_benefits", period)
        if not np.any(benefits):
            return benefits
        year = period.this_year
        home = person.spm_unit
        child = person("dc_pap_eligible_child", period)
        unrelated_child = dc_tanf_unrelated_child(person, period)
        related_child = child & ~unrelated_child
        old_enough, parent, others_named, one_family = dc_tanf_parent_entries(
            person, period, related_child
        )
        filer = person("is_tax_unit_head_or_spouse", period)
        claims = filer & person.tax_unit.any(related_child)
        other_adult = ~child & ~claims
        possible_parent = other_adult & old_enough

        # Without entries, an adult who claims the children is taken for a parent,
        # unless another adult could be that adult's child and their parent.
        age = person("age", year)
        may_be_grandparent = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(home):
            gap = age - age[member]
            may_be_grandparent |= (
                (member >= 0) & possible_parent[member] & (gap >= PARENT_AGE_GAP)
            )
        counted_children = person("own_children_in_household", year) > 0
        entered = home.any(counted_children | parent | others_named)
        is_parent = where(entered, parent, claims & ~may_be_grandparent)
        # A parent whose spouse isn't the child's parent may choose to stay out of
        # the unit (4-205.15(a)(1)). Another relative can't join it while a parent
        # lives in the home (4-205.15(d)).
        with_other_filer = filer & person.tax_unit.any(filer & ~is_parent)
        parent_in_unit = is_parent & ~with_other_filer

        # Children without a common parent are two units. So is a pregnant person
        # beside another family.
        returns = home.sum(claims & person("is_tax_unit_head", period))
        several = home.sum(related_child) > 1
        in_doubt = entered | home.any(
            possible_parent | (related_child & has_parent_ids(person, year))
        )
        pregnant = person("is_pregnant", year)
        two_units = (~one_family & ((returns > 1) | (several & in_doubt))) | home.any(
            pregnant & ~child & ~is_parent
        )
        # Without a child at home, the pregnant person alone is the unit.
        expecting = pregnant & ~home.any(related_child) & (home.sum(pregnant) == 1)
        # 4-205.15(e)(3) leaves out a noncitizen without an eligible status.
        adult = (parent_in_unit & ~two_units) | expecting
        adult &= person("dc_tanf_immigration_status_eligible_person", period)
        in_tanf_unit = (related_child & ~two_units) | adult
        # In General Assistance for Children only siblings share a unit.
        in_gac_unit = unrelated_child & (home.sum(unrelated_child) == 1)
        # An SSI recipient isn't in the unit (4-205.15(e)(1)).
        counts = (in_tanf_unit | in_gac_unit) & ~dc_tanf_receives_ssi(person, period)
        return benefits * counts
