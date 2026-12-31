from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_high_school_parent import (
    entered_spouse,
    reported_parent_status,
    share_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


def student_waiver(spm_unit, period, student, age, filer):
    person = spm_unit.members
    year = period.this_year
    holder = person.simulation.get_holder("wa_wccc_high_school_parent")
    if period in holder.get_input_periods(person.simulation.branch_name):
        return spm_unit.any(student)

    # At 14 and 15 K-12 attendance alone can still mean middle school.
    student = student & ((age >= 16) | person("is_in_secondary_school", year))
    eligible = person("wa_wccc_eligible_child", period)
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    one, two = co_resident_parent_indices(person, year)
    open_slot = (first == 0) | (second == 0)
    spouse = entered_spouse(person, year)
    partner = where(spouse >= 0, spouse, np.arange(person.count))
    _, denied, confirmed = reported_parent_status(person, year)
    count = max_(person("own_children_in_household", year), confirmed.astype(int))
    known = (count > 0) | (linked_child_count(person, year) > 0)
    at_home = (age < 19) & ~filer & ~known & open_slot
    needed = person.spm_unit.sum(at_home) - at_home.astype(int)
    # A linked child who isn't among those needed uses up the parent's count.
    free = count - linked_child_count(person, year, ~at_home)
    covers_all = max_(free, free[partner]) >= needed
    outsiders = (
        person.spm_unit.sum(known)
        - known.astype(int)
        - ((spouse >= 0) & known[partner]).astype(int)
    )
    head = person("is_tax_unit_head", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    rows = np.arange(person.count)
    covered = person.filled_array(False)
    # Evaluate each possible student for the child on this row. Different
    # students may cover different children, but the unit pays one copay.
    for pupil in group_member_indices(person.spm_unit):
        other = partner[pupil]
        named = (one == pupil) | (two == pupil) | (one == other) | (two == other)
        claimed = (head[pupil] & (tax_unit[pupil] == tax_unit)) | (
            head[other] & (tax_unit[other] == tax_unit)
        )
        sibling = share_parent(first, second, max_(one, two), pupil)
        inferred = (
            open_slot
            & ~denied[pupil]
            & ~sibling
            & (covers_all[pupil] | (claimed & (outsiders[pupil] == 0)))
        )
        covered |= (pupil >= 0) & (pupil != rows) & student[pupil] & (named | inferred)
    return spm_unit.any(eligible) & ~spm_unit.any(eligible & ~covered)


class wa_wccc_copay_waived(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington WCCC copayment is waived"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0075",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0024",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.814",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_in_school = person("is_in_k12_school", period.this_year)
        age = person("age", period.this_year)
        # WAC 110-15-0075(5)(a) waives the copay for parents age 21 or younger
        # who attend high school or work toward an equivalency certificate.
        p = parameters(period).gov.states.wa.dcyf.wccc.copay
        parent = person("wa_wccc_high_school_parent", period)
        is_student = is_in_school | (p.equivalency_waiver_applies & parent)
        is_teen_parent = (
            is_head_or_spouse & is_student & (age <= p.teen_parent_age_limit)
        )
        any_teen_parent = spm_unit.sum(is_teen_parent) > 0
        # RCW 43.216.814(1), (3)(c) prohibits a copay regardless of tax
        # role. Only equivalency training has an age limit, applied upstream.
        student_parent = False
        if p.equivalency_waiver_applies and np.any(parent):
            student_parent = student_waiver(
                spm_unit, period, parent, age, is_head_or_spouse
            )
        # WAC 110-15-0075(5)(c)(i) waives the copay for HGP families.
        # WAC 110-15-0075(5)(c)(ii) also waives it for WAC 110-15-0024
        # categorical families (CPS/CWS/specialty courts), which we don't
        # track at the moment.
        # WAC 110-15-0075(5)(b) waives it for ECE-workforce employees, which
        # we don't track at the moment.
        is_hgp_eligible = spm_unit("wa_wccc_hgp_eligible", period)
        return any_teen_parent | student_parent | is_hgp_eligible
