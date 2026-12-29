from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.hhs_smi import smi_size_factor
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def ccap_parent_activity(person, period):
    """Individual work or study under manual §4070-3 D."""
    has_earning = (
        add(person, period, ["employment_income", "self_employment_income"]) > 0
    )
    hours_worked = person("weekly_hours_worked", period.this_year)
    is_student = person("is_full_time_student", period.this_year)
    return has_earning | (hours_worked > 0) | is_student


def ccap_family(person, period, parameters):
    """Identify parents and spouses only where every eligible child has an adult parent."""
    if period.start.year < FIRST_MODELED_YEAR:
        # The age limits have no value before then, so nobody can be left out.
        nobody = person.filled_array(False)
        return nobody, nobody, ~nobody
    year = period.this_year
    adult = (
        person("age", year)
        >= parameters(period).gov.states.ak.dpa.ccap.age_threshold.adult
    )
    unit = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, period)
    first = where((first >= 0) & (unit[first] == unit), first, -1)
    second = where((second >= 0) & (unit[second] == unit), second, -1)

    child = person("ak_ccap_child_eligible", period)
    has_adult = ((first >= 0) & adult[first]) | ((second >= 0) & adult[second])
    settled = person.spm_unit.any(child) & ~person.spm_unit.any(child & ~has_adult)
    if not np.any(settled):
        return settled, settled, ~settled
    named = np.zeros(person.count, dtype=bool)
    named[first[child & (first >= 0)]] = True
    named[second[child & (second >= 0)]] = True
    # Only a parent of another eligible child can be the grandparent here.
    has_named_parent = ((first >= 0) & named[first]) | ((second >= 0) & named[second])

    # 7 AAC 41.013(3): add the other parent of a shared minor once.
    pair = (first >= 0) & (second >= 0) & (first != second)
    shared = ~adult & pair
    co_parent = np.zeros(person.count, dtype=bool)
    co_parent[first[pair]] = True
    co_parent[second[pair]] = True
    add_first = shared & named[second]
    add_second = shared & named[first]
    named[first[add_first]] = True
    named[second[add_second]] = True

    # A zero ID is unknown. An unmatched nonzero ID names an absent parent.
    incomplete = (
        child
        & settled
        & (
            ((first >= 0) & adult[first] & (person("parent_2_id", year) == 0))
            | ((second >= 0) & adult[second] & (person("parent_1_id", year) == 0))
        )
    )
    own = person("own_children_in_household", year)
    if np.any(incomplete) and np.any(own > 0):
        age = person("age", year)
        younger = np.zeros(person.count, dtype=int)
        rows = np.arange(person.count)
        known = where(first >= 0, first, second)
        for member in group_member_indices(person.household):
            gap = (member >= 0) & (age - age[member] >= PARENT_AGE_GAP)
            younger += gap
        inferred = adult & (own >= 1) & (own >= younger)
        for member in group_member_indices(person.household):
            match = (
                inferred
                & (member >= 0)
                & incomplete[member]
                & (unit == unit[member])
                & (age - age[member] >= PARENT_AGE_GAP)
                & (rows != known[member])
            )
            named |= match
            co_parent |= match
            co_parent[known[member[match]]] = True

    spouse = _ssi_spouse_index(person, year)
    joint = person("is_tax_unit_head_or_spouse", year) & person.tax_unit(
        "tax_unit_married", year
    )
    # 7 AAC 41.013(1): an inactive single adult child and their children
    # form a separate family from the grandparent and their minor children.
    separate = (
        settled & named & adult & has_named_parent & ~co_parent & (spouse < 0) & ~joint
    )
    if np.any(separate):
        fallback = person.spm_unit("meets_ccdf_activity_test", year)
        named &= ~(separate & ~ccap_parent_activity(person, period) & ~fallback)

    partner = (spouse >= 0) & (unit[spouse] == unit) & named[spouse]
    for member in group_member_indices(person.tax_unit):
        partner |= (
            joint
            & (member >= 0)
            & joint[member]
            & named[member]
            & (unit[member] == unit)
        )
    parents = named | partner

    child_of_parent = ((first >= 0) & named[first]) | ((second >= 0) & named[second])
    family = parents | (child_of_parent & ~adult)
    # Only exclude a minor with a known excluded adult parent and no
    # parent in the family. Unknown parent IDs alone prove nothing.
    outside = adult & ~family
    names_outside = ((first >= 0) & outside[first]) | ((second >= 0) & outside[second])
    names_family = ((first >= 0) & family[first]) | ((second >= 0) & family[second])
    members = ~settled | family | (~adult & (~names_outside | names_family))
    return settled, parents, members


def ccap_smi(spm_unit, period, parameters):
    """Keep entered SMI, adjusting its size factor only for excluded members."""
    size = spm_unit("spm_unit_size", period.this_year)
    excluded = spm_unit.sum(~spm_unit.members("ak_ccap_family_member", period))
    family_factor = smi_size_factor(size - excluded, period, parameters)
    unit_factor = smi_size_factor(size, period, parameters)
    smi = spm_unit("hhs_smi", period)
    return (smi * (family_factor / unit_factor)).astype(smi.dtype)


class ak_ccap_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Alaska CCAP family"
    documentation = (
        "Alaska counts parents, their spouses and their children under 18. "
        "Parents who share a minor child count together. Name both parents "
        "if both live in the home. A blank ID is unknown, though an own-child "
        "count can identify a second parent. If any eligible child lacks an "
        "ID linking them to an adult in the SPM unit, everyone in it counts. "
        "Months after an 18th birthday during certification are not modeled."
    )
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=195"

    def formula(person, period, parameters):
        # Manual §4070-4 A.1 excludes co-resident extended family. Without
        # enough links, a separate filer could equally be a child's parent.
        _, _, members = ccap_family(person, period, parameters)
        return members
