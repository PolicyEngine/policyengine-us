from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    is_parent_of_child_in_spm_unit,
)


def _count_explained_by_adults(person, year, first, second, full, own_children):
    # A dependent can report a grown child on the same return. Count a
    # named child only once and never displace two known parents.
    age = person("age", year)
    adult_filer = (age >= 18) & person("is_tax_unit_head_or_spouse", year)
    index = np.arange(person.count)
    possible = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.tax_unit):
        named = (first[member] == index) | (second[member] == index)
        # Without a link, allow a wider age difference between co-parents.
        grown = (age >= age[member] + 15) & ~full[member]
        possible += (member >= 0) & adult_filer[member] & (named | grown)
    reported = person("is_parent_of_filer_or_spouse", year)
    return (
        person("is_tax_unit_dependent", year)
        & (own_children > 0)
        & (own_children <= max_(possible, reported))
    )


def _counts_force_shared_minor(
    person,
    year,
    named,
    partner,
    own_children,
    age,
    units,
    one,
    two,
    full,
    known_id,
    first,
    second,
):
    # Compare each partner only with a named parent in the same home and
    # benefit unit. Household counts may include children outside that unit.
    index = np.arange(person.count)
    ids = person("person_id", year)
    result = np.zeros(person.count, dtype=bool)
    if not np.any(partner & (own_children > 0)):
        return result
    others = person.household.nb_persons() - 2
    for parent in group_member_indices(person.household):
        pair = (
            partner
            & (age >= 18)
            & (parent >= 0)
            & (parent != index)
            & named[parent]
            & (age[parent] >= 18)
            & (units[parent] == units)
            & (own_children > 0)
            & (own_children[parent] > 0)
        )
        # The older adult could be counting the younger one.
        overlap = own_children + own_children[parent] - others
        overlap -= np.abs(age - age[parent]) >= PARENT_AGE_GAP
        candidates = pair & (overlap > 0)
        if not np.any(candidates):
            continue
        minors = np.zeros(person.count, dtype=int)
        alternatives = np.zeros(person.count, dtype=int)
        for member in group_member_indices(person.household):
            other = (member >= 0) & (member != index) & (member != parent)
            a, b = one[member], two[member]
            # Repeating a parent ID leaves the other slot open.
            blank_a = a == 0
            blank_b = (b == 0) | (b == a)
            parent_a = blank_a | (a == ids[parent])
            parent_b = blank_b | (b == ids[parent])
            # Only an unresolved ID can stand for an unidentified partner.
            partner_a = blank_a | where(known_id, a == ids, first[member] < 0)
            partner_b = blank_b | where(known_id, b == ids, second[member] < 0)
            possible = other & ((parent_a & partner_b) | (parent_b & partner_a))
            minor = (age[member] < 18) & (units[member] == units)
            minors += possible & minor & (~full[member] | ~known_id)
            # An adult child or a child in another unit can explain overlap.
            alternatives += possible & ~minor
        result |= (
            candidates & (overlap > alternatives) & (overlap <= minors + alternatives)
        )
    return result


class mn_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Minnesota CCAP based on authorized activity"
    definition_period = MONTH
    defined_for = StateCode.MN
    documentation = (
        "Enter both parent IDs on the child, including a parent filing "
        "separately. Two distinct IDs exclude a partner unless one of them "
        "is the partner's or the couple shares another child under 18 at home. "
        "If the partner's own ID is left out, the counts in "
        "own_children_in_household decide. With a "
        "blank slot the partner remains a possible parent. For two separate "
        "filers and a child with one parent ID, own_children_in_household "
        "identifies both parents if each filer counts everybody else but the "
        "other filer, neither filer has a parent ID entered, and two such "
        "children are minors or in care, or the "
        "unnamed filer is less than 12 years older than the named parent. A dependent "
        "may count an adult filer or spouse as a child. Age gaps are estimates. "
        "For an older dependent co-parent, name both parents on the child "
        "or identify the unmarried partner. Use "
        "is_grandparent_raising_grandchild for "
        "a grandparent providing care."
    )
    reference = (
        # CCAP Policy Manual sections 4.1, 4.6.1, 5.3 and 5.9.
        "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf",
        "https://www.revisor.mn.gov/rules/3400.0040/#rule.3400.0040.5",
        # Minnesota family definition, subdivision 14.
        "https://www.revisor.mn.gov/statutes/cite/142E.01",
        # Minn. Stat. 142E.12, subd. 1(b) — minimum weekly hours for an
        # employed caretaker (20).
        "https://www.revisor.mn.gov/statutes/cite/142E.12",
        # Minn. Rules 3400.0040, subp. 8(E) — continuing eligibility.
        "https://www.revisor.mn.gov/rules/3400.0040/#rule.3400.0040.8.E",
        "https://www.revisor.mn.gov/rules/3400.0175/#rule.3400.0175.2",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.ccap.activity
        person = spm_unit.members
        year = period.this_year
        filer = person("is_tax_unit_head_or_spouse", year)
        child = person("mn_ccap_eligible_child", period)
        # Section 5.3: a separate return may belong to a parent or spouse.
        parent = is_parent_of_child_in_spm_unit(person, year, child)
        first, second = co_resident_parent_indices(person, year)
        units = spm_unit.members_entity_id
        linked = ((first >= 0) & (units[first] == units)) | (
            (second >= 0) & (units[second] == units)
        )
        head = person("is_tax_unit_head", year)
        own_children = person("own_children_in_household", year)
        partner = person("is_unmarried_partner_of_household_head", year)
        current_rules = parameters(
            period
        ).gov.states.mn.dcyf.ccap.certification_and_weekly_rules_in_effect
        if current_rules:
            # A nonresident parent's ID still occupies a slot.
            one = person("parent_1_id", year)
            two = person("parent_2_id", year)
            full = (one != 0) & (two != 0) & (one != two)
            age = person("age", year)
            named = is_parent_of_child_in_spm_unit(person, year, child & linked)
            # Manual 5.9: a shared minor can be too old for subsidized care.
            shared = (
                (age < 18)
                & (first >= 0)
                & (second >= 0)
                & (units[first] == units)
                & (units[second] == units)
                & (named[first] | named[second])
            )
            # A generated row number cannot identify an unrelated partner.
            known_id = reported(person, "person_id", year) & (
                person("person_id", year) != 0
            )
            partner = partner & (
                person.spm_unit.any(child & ~full)
                | is_parent_of_child_in_spm_unit(person, year, shared)
                | _counts_force_shared_minor(
                    person,
                    year,
                    named,
                    partner,
                    own_children,
                    age,
                    units,
                    one,
                    two,
                    full,
                    known_id,
                    first,
                    second,
                )
            )
            explained = _count_explained_by_adults(
                person, year, first, second, full, own_children
            )
            parent = named | (parent & ~explained)

            # Only two separate filers who both report everybody else as their
            # own children can complete a partial link. Do not guess among
            # other claimants.
            others = person.household.nb_persons() - 2
            claimant = head & (age >= 18) & (own_children == others)
            partial = linked & ((one == 0) ^ (two == 0))
            partial_links = person.spm_unit.sum(child & partial)
            unambiguous = (
                (person.spm_unit.nb_persons() == others + 2)
                & (person.spm_unit.sum(claimant) == 2)
                & (partial_links > 0)
                & ~person.spm_unit.any(claimant & ((one != 0) | (two != 0)))
            )
            # Even if the older filer counts the named parent, at least one
            # of two minors is shared. Manual 5.9 includes a shared minor
            # even when only the younger sibling needs care.
            named_age = person.spm_unit.sum(age * (named & claimant))
            near_in_age = age < named_age + PARENT_AGE_GAP
            minor_links = person.spm_unit.sum((age < 18) & partial)
            siblings = ((partial_links > 1) | (minor_links > 1)) & (named_age > 0)
            parent |= claimant & unambiguous & (near_in_age | siblings)

        caretaker = (filer & person.tax_unit.any(child)) | parent
        spouse = person.marital_unit.any(caretaker)
        if current_rules:
            spouse &= ~child
        caretaker |= spouse | partner
        caretaker |= person("is_grandparent_raising_grandchild", year)

        # Retain all filers unless every eligible child has a parent in
        # this unit, a two-filer return or a head reporting own children.
        known = (
            linked
            | (person.tax_unit.sum(filer) >= 2)
            | person.tax_unit.any(head & (own_children > 0))
        )
        settled = person.spm_unit.any(child) & ~person.spm_unit.any(child & ~known)
        is_caretaker = where(settled, caretaker, filer)
        # Use the pre-labor-supply-response hours to avoid a circular
        # dependency in reform and microsimulation runs.
        hours_worked = person("weekly_hours_worked_before_lsr", period.this_year)
        is_student = person("is_full_time_student", period.this_year)
        # A caretaker is in an authorized activity when employed at least the
        # minimum weekly hours or enrolled as a full-time student (education is
        # itself an authorized activity under section 4.6.6.9).
        in_activity = (hours_worked >= p.min_weekly_hours) | is_student
        # Section 4.6.1: in a two-caretaker family at least one caretaker must
        # be in an authorized activity; the other must be in an activity or
        # "unable to provide care" (a medical condition, being incapacitated or
        # institutionalized, or house arrest). is_disabled is the fallback
        # medical-condition signal.
        unable_to_provide_care = (
            person("is_disabled", period.this_year)
            | person("is_incapable_of_self_care", period.this_year)
            | person("is_incarcerated", period)
            | person("in_out_of_home_care_facility", period.this_year)
            | person("is_in_residential_care_facility", period)
        )
        no_inactive_caretaker = (
            spm_unit.sum(is_caretaker & ~in_activity & ~unable_to_provide_care) == 0
        )
        has_active_caretaker = spm_unit.sum(is_caretaker & in_activity) > 0
        # Families receiving MFIP or DWP meet the activity requirement through
        # their employment plan (section 4.6.3). The minimum-wage test and the
        # job-search, education, and training pathways are not separately
        # tracked, so the meets_ccdf_activity_test input covers them.
        on_mfip_or_dwp = spm_unit("is_tanf_enrolled", period)
        fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
        # Section 4.6.9: families experiencing homelessness are exempt from the
        # activity requirement. We don't track the length of the exemption at the
        # moment (the manual limits it to roughly the first three months), so a
        # household flagged as homeless is treated as meeting the requirement for
        # the full period.
        is_homeless = spm_unit.household("is_homeless", period.this_year)
        active = (
            on_mfip_or_dwp | fallback | (no_inactive_caretaker & has_active_caretaker)
        )
        if not current_rules:
            return is_homeless | active
        enrolled = spm_unit("mn_ccap_enrolled", period)
        at_redetermination = spm_unit("mn_ccap_at_redetermination", period)
        activity_end = spm_unit("mn_ccap_activity_end_date", period)
        # Include the last month with any covered day. An end on the first
        # day of a month leaves that month and the next two covered.
        day_before_end = activity_end - np.timedelta64(1, "D")
        first_uncovered_month = (
            day_before_end.astype("datetime64[M]") + p.extended_eligibility_months + 1
        )
        month = np.datetime64(period.start.date, "M")
        ended = activity_end.astype("datetime64[M]") <= month
        search_ended = spm_unit("mn_ccap_job_search_ended", period)
        continuing = (
            enrolled
            & ~search_ended
            & ~at_redetermination
            & (month < first_uncovered_month)
        )
        # A reported end of ALL activity supersedes annual work and study
        # information and the presumption of participation in an MFIP plan.
        return is_homeless | continuing | (~ended & active)
