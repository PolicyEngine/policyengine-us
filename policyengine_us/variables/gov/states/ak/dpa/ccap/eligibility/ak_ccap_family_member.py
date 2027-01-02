from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.hhs_smi import smi_size_factor
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


def ccap_parent_activity(person, period, business_evidence=True):
    """Individual work or study under manual §4070-3 D."""
    has_earning = (
        add(person, period, ["employment_income", "self_employment_income"]) > 0
    )
    hours_worked = person("weekly_hours_worked", period.this_year)
    is_student = person("is_full_time_student", period.this_year)
    activity = has_earning | (hours_worked > 0) | is_student
    # January 2023 manual §§4080-2 H–J: assess each business separately.
    if business_evidence and period.start.year >= 2023:
        year = period.this_year
        partnership = person("partnership_income", year).astype(np.float64)
        corporation = person("s_corp_income", year).astype(np.float64)
        # As for countable earnings, use the total only without separate amounts.
        combined_only = (partnership == 0) & (corporation == 0)
        # Passive income is reported net. A loss in the other business can
        # explain the entire difference between gross gains and that entry.
        net = where(
            combined_only,
            person("partnership_s_corp_income", year),
            partnership + corporation,
        )
        # The passive subset is income but does not establish work. Compare
        # annual cents before dividing the income into monthly amounts.
        passive = person("passive_partnership_s_corp_income", year).astype(np.float64)
        active_share = reported(person, "passive_partnership_s_corp_income", year) & (
            np.rint(net * 100) > np.rint(max_(passive, 0) * 100)
        )
        # Zero hours rule out inferring work from profit. A blank does not.
        business = ~reported(person, "weekly_hours_worked", year) & (
            (person("sstb_self_employment_income", period) > 0)
            | (person("farm_operations_income", period) > 0)
            | active_share
        )
        if np.any(business & ~activity):
            inactive = ~(activity | business)
            activity |= business & ~possible_inactive_parent(person, period, inactive)
    return activity


def accounted_children(person, year):
    """Count the filer or spouse once, even if a parent ID confirms the answer."""
    linked = linked_child_count(person, year)
    parent = person("is_parent_of_filer_or_spouse", year)
    if np.any(parent):
        filers = person("is_tax_unit_head_or_spouse", year)
        linked += parent & (linked_child_count(person, year, filers) == 0)
    return linked


def excludes_filer(person, year):
    """A blank relationship answer leaves the filer as a possible child."""
    return reported(person, "is_parent_of_filer_or_spouse", year) & ~person(
        "is_parent_of_filer_or_spouse", year
    )


def possible_inactive_parent(person, period, inactive):
    """Keep the prior activity result if an inactive person could be a co-parent."""
    year = period.this_year
    age = person("age", year)
    own = person("own_children_in_household", year)
    # An explicit zero or a count fully explained by links rules out
    # another child. A spare count can refer to the child or to the farmer.
    unknown = ~reported(person, "own_children_in_household", year) & (own == 0)
    spare = own > accounted_children(person, year)
    not_filers_parent = excludes_filer(person, year)
    candidate = inactive & (((age >= 16) & unknown) | spare)
    if not np.any(candidate):
        return person.filled_array(False)
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    incomplete = person("ak_ccap_child_eligible", period) & (
        (first == 0) | (second == 0)
    )
    # Without a count, a 16–20-year-old could be a sibling or a parent.
    # Keep the prior award until the other parent is identified.
    young_unknown = unknown & (age <= 20)
    gap = where(age <= 18, 13, PARENT_AGE_GAP)
    partly_named = (first != 0) | (second != 0)
    ids = person("person_id", year)
    unit = person.spm_unit.reference_entity.members_entity_id
    possible = person.filled_array(False)
    # Only a filer at least 15 years younger can be the child that a count means.
    filers = person("is_tax_unit_head_or_spouse", year)
    could_mean_filer = person.filled_array(False)
    for member in group_member_indices(person.household):
        could_mean_filer |= (
            (member >= 0)
            & (unit == unit[member])
            & filers[member]
            & (age - age[member] >= PARENT_AGE_GAP)
        )
    for member in group_member_indices(person.household):
        possible |= (
            candidate
            & (member >= 0)
            & (unit == unit[member])
            & incomplete[member]
            & (unknown | partly_named[member] | not_filers_parent | ~could_mean_filer)
            & (
                young_unknown
                | (spare & (age <= 18) & partly_named[member])
                | (age - age[member] >= gap)
            )
            & ((ids == 0) | ((ids != first[member]) & (ids != second[member])))
        )
    return person.spm_unit.any(possible)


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
    # §4070-4 A.1 excludes a dependent grandparent whose only counted
    # child is the adult raising the only unlinked minor in the home.
    own = person("own_children_in_household", year)
    linked = accounted_children(person, year)
    grandparent = person.filled_array(False)
    if np.any(adult & (own == 1) & (linked == 1)):
        unlinked = (
            child
            & (person("parent_1_id", year) == 0)
            & (person("parent_2_id", year) == 0)
        )
        raising = (
            adult
            & (own > linked)
            & person("is_tax_unit_head_or_spouse", year)
            & person.spm_unit.any(unlinked)
            & (person.spm_unit.sum(~adult) == 1)
        )
        grandparent[first[raising & (first >= 0)]] = True
        grandparent[second[raising & (second >= 0)]] = True
        grandparent |= (
            person("is_parent_of_filer_or_spouse", year)
            & person.tax_unit.any(raising)
            & person.spm_unit.any(raising)
        )
        grandparent &= (
            adult & (own == 1) & (linked == 1) & person("is_tax_unit_dependent", year)
        )
    if not np.any(settled):
        return settled, settled, ~grandparent
    # Manual §4210-2 keeps children through renewal. Named parents remain
    # in the family regardless of age and have already counted in has_adult.
    adult = adult & ~minor_at_certification(person, period, parameters)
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
        (child | ~adult)
        & settled
        & (
            ((first >= 0) & adult[first] & (person("parent_2_id", year) == 0))
            | ((second >= 0) & adult[second] & (person("parent_1_id", year) == 0))
        )
    )
    role_only = adult & (own == 0) & (linked == 0) & person("is_parent", year)
    own = where(role_only, 1, own)
    if np.any(incomplete) and np.any(own > 0):
        age = person("age", year)
        younger = np.zeros(person.count, dtype=int)
        rows = np.arange(person.count)
        known = where(first >= 0, first, second)
        not_filers_parent = excludes_filer(person, year)
        filers = person("is_tax_unit_head_or_spouse", year)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        # With an explicit count and a negative answer, consider every
        # younger nonfiler before inferring the other parent of a child in care.
        count_nonfilers = not_filers_parent & ~role_only & (own > linked)
        minimum_gap = where(count_nonfilers, 1, PARENT_AGE_GAP)
        for member in group_member_indices(person.household):
            gap = (member >= 0) & (age - age[member] >= minimum_gap)
            younger += gap & ~(
                not_filers_parent & filers[member] & (tax_unit == tax_unit[member])
            )
        candidate = adult & (own >= 1) & (own >= younger)
        inferred = candidate & (own > linked)
        # A minor naming this adult may also belong to the parent in care.
        # A missing count on that parent cannot rule out a shared child.
        open_minor = np.zeros(person.count, dtype=bool)
        open_minor[known[incomplete & ~adult]] = True
        accounted = (own > 0) & (own == linked)
        for member in group_member_indices(person.household):
            possible = candidate & open_minor & ~accounted[known[member]]
            match = (
                (inferred | possible)
                & (member >= 0)
                & child[member]
                & incomplete[member]
                & (unit == unit[member])
                & (age - age[member] >= minimum_gap)
                & ~(not_filers_parent & filers[member] & (tax_unit == tax_unit[member]))
                & (rows != known[member])
            )
            named |= match
            co_parent |= match
            co_parent[known[member[match]]] = True

        # Use one snapshot so a newly added parent cannot bring in another.
        in_care = named.copy()
        for member in group_member_indices(person.household):
            other = known[member]
            shared = (
                inferred
                & (member >= 0)
                & incomplete[member]
                & ~adult[member]
                & (unit == unit[member])
                & (age - age[member] >= PARENT_AGE_GAP)
                & (rows != other)
                & (in_care | in_care[other])
            )
            named |= shared
            named[other[shared]] = True
            co_parent |= shared
            co_parent[other[shared]] = True

    spouse = person("ssi_co_resident_spouse_index", year)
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
    return settled, parents, members & ~grandparent


MONTHS_CERTIFIED = 12
# Alaska certified families for six months before July 1, 2017.
TWELVE_MONTHS_SINCE = np.datetime64("2017-07")
# Manual 2026, section 4185-6: an application after the first day of a month
# gets a thirteenth month.
ADDED_MONTH_SINCE = np.datetime64("2026-12")


def months_certified(start):
    """Count the calendar months of a certification that began on this date."""
    first = start.astype("datetime64[M]")
    return MONTHS_CERTIFIED + ((start > first) & (first >= ADDED_MONTH_SINCE))


def certification_start(spm_unit, period):
    """Advance older dates by complete certification periods (7 AAC 41.305(a))."""
    start = spm_unit("ak_ccap_certification_start_date", period)
    first = start.astype("datetime64[M]")
    elapsed = (np.datetime64(period.start.date, "M") - first).astype(int)
    # A renewal begins on the first of a month, so it runs twelve months.
    since_renewal = elapsed - months_certified(start)
    renewed = first + elapsed - since_renewal % MONTHS_CERTIFIED
    renews = (since_renewal >= 0) & (renewed >= TWELVE_MONTHS_SINCE)
    return np.where(renews, renewed.astype("datetime64[D]"), start)


def months_since_certification(spm_unit, period):
    """Count months since a running certification began, 0 in its first month or without one."""
    start = certification_start(spm_unit, period)
    month = np.datetime64(period.start.date, "M")
    months = (month - start.astype("datetime64[M]")).astype(int)
    return np.where((months > 0) & (months < months_certified(start)), months, 0)


def minor_at_certification(person, period, parameters):
    """Use last year's age only for a certification that began last year."""
    months = months_since_certification(person.spm_unit, period)
    # Until 2017 a child left the family after the month of the birthday
    # (manual of December 2011, section 300).
    previous_year = (months >= period.start.month) & (period.start.year >= 2018)
    if not np.any(previous_year):
        return previous_year
    adult_age = parameters(period).gov.states.ak.dpa.ccap.age_threshold.adult
    return previous_year & (person("age", period.this_year.offset(-1)) < adult_age)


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
        "if both live in the home. A count covering everyone at least 15 "
        "years younger can identify a shared minor outside care if it exceeds "
        "the number naming that parent. A parent role alone supplies one child. "
        "If a minor's other ID is blank and the parent of the child in care "
        "omits their count, a possible co-parent can still count. "
        "If any eligible child lacks an "
        "ID linking them to an adult in the SPM unit, everyone in it counts "
        "except a dependent grandparent whose only child is the adult "
        "raising the sole unlinked minor, identified by parent ID or relationship answer. "
        "A child who turns 18 during certification can stay until renewal "
        "when their age at certification is known."
    )
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=195",
        "https://web.archive.org/web/20170630090223/http://dhss.alaska.gov/dpa/Documents/dpa/programs/ccare/Documents/Manuals-Brochures/Child-Care-Assistance-Policy-Procedure-Manual.pdf#page=88",
        "https://web.archive.org/web/20170930092857/http://dhss.alaska.gov/dpa/Documents/dpa/programs/ccare/Documents/Manuals-Brochures/Child-Care-Assistance-Program-Policies-and-Procedures.pdf#page=136",
    )

    def formula(person, period, parameters):
        # Manual §4070-4 A.1 excludes co-resident extended family. Without
        # enough links, a separate filer could equally be a child's parent.
        _, _, members = ccap_family(person, period, parameters)
        return members
