from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility.nv_ccdp_protective_care_group import (
    certificate_age,
    child_of_foster_teen,
    foster_parent_is_minor,
    nv_ccdp_child_in_month,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
    medicaid_parent_indices,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


class nv_ccdp_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Nevada CCDP based on Purpose of Care activity"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=76",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=40",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=66",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        child = person("nv_ccdp_eligible_child", period)
        in_protective_care = child & (
            person("is_in_foster_care", period)
            | person("receives_or_needs_protective_services", period.this_year)
        )
        minor = person("is_child", period.this_year)
        return _ordinary_activity(spm_unit, period, child, minor) | spm_unit.any(
            in_protective_care
        )

    def formula_2024_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        child = nv_ccdp_child_in_month(person, period, parameters)
        return (~spm_unit.any(child) & _unit_activity(spm_unit, period)) | spm_unit.any(
            child & nv_ccdp_child_activity(spm_unit, period, parameters)
        )


def nv_ccdp_child_activity(spm_unit, period, parameters):
    person = spm_unit.members
    year = period.this_year
    placed = person("nv_ccdp_protective_care_group", period) > 0
    child = nv_ccdp_child_in_month(person, period, parameters)
    # Without a recorded license, check the named parents in addition
    # to the ordinary activity test for the foster teenager's child.
    served, teen_row = child_of_foster_teen(person, period, parameters)
    served = served & placed
    placed = placed & ~served
    foster = person("is_in_foster_care", period)
    protected = foster | person("receives_or_needs_protective_services", year)
    # State Plan 2.2.2(h) waives the activity case by case for a child who
    # receives protective services, wherever the child lives.
    waiver = (placed | protected) & person(
        "nv_ccdp_protective_care_activity_waiver", period
    )
    # The foster teenager's caretakers don't decide about the other children.
    # MS 450.1 covers school attendance by a minor parent in foster care.
    minor = where(
        foster,
        foster_parent_is_minor(person, period, parameters),
        person("is_child", year),
    )
    own = _ordinary_activity(spm_unit, period, child & ~placed & ~served, minor)
    ordinary = spm_unit.project(own)
    if np.any(served):
        toddler = _ordinary_activity(
            spm_unit, period, child & served, minor, parameters
        )
        ordinary = where(served, spm_unit.project(toddler), ordinary)
    if not np.any(placed):
        return ordinary | waiver

    # MS 216.4: verify the foster or CPS caretakers' purpose of care.
    # The group is a child placed with a licensed family (MS 216.4.3), so the
    # placement already implies the license. Use the parents entered as
    # licensed. If the home enters none, use the filers who claim the child.
    active, covered = _activity_status(
        person, period, _minor_parents(person, period, minor)
    )
    licensed = person("is_licensed_foster_parent", period) & ~placed
    claimant = (
        person.tax_unit.any(placed)
        & person("is_tax_unit_head_or_spouse", year)
        & ~placed
    )
    caretaker = where(spm_unit.project(spm_unit.any(licensed)), licensed, claimant)
    verified = spm_unit.any(caretaker & active) & ~spm_unit.any(caretaker & ~covered)
    verified |= spm_unit("meets_ccdf_activity_test", year)
    # MS 440: a homeless household makes its own self-sufficiency plan.
    verified |= spm_unit.household("is_homeless", year)
    result = where(placed, spm_unit.project(verified), ordinary)
    # MS 216.4.3.1 asks the foster parents on the license, and MS 219 and 450.1
    # each parent at home. A plan, a referral or cash aid covers the unit as before.
    has_license = spm_unit.project(spm_unit.any(licensed))
    # From age 18 the parent's own activity can replace the license holder's.
    both = spm_unit.project(verified) | (active[teen_row] & ~minor[teen_row])
    plan = spm_unit.project(_unit_activity(spm_unit, period))
    # Another home's is_tanf_enrolled entry blanks reported receipt.
    own_tanf = reported(spm_unit, "is_tanf_enrolled", period)
    parent_plan = plan | spm_unit.project(~own_tanf & spm_unit("receives_tanf", period))
    # MS 450.1. A blank school answer defaults to attendance for a minor.
    # The child's certificate preserves eligibility across a parent's birthday.
    age = each_age_in_month(person, period)
    protected_age = certificate_age(person, period, age)
    certified = person.spm_unit("nv_ccdp_in_certification_period", period)
    k12 = person("is_in_k12_school", year)
    answered = reported(person, "is_in_k12_school", year)
    limit = parameters(
        period
    ).gov.states.nv.dwss.ccdp.eligibility.foster_minor_parent_age_limit
    parents_ok = np.ones(person.count, dtype=bool)
    first, second = co_resident_parent_indices(person, year)
    # MS 219 applies across family and poverty units. Keep the ordinary
    # match as a fallback where the household counts are inconclusive.
    counts = person("own_children_in_household", year)
    other = _resident_parent(person, year, served, teen_row, counts)
    first = where((other >= 0) & (person("parent_1_id", year) == 0), other, first)
    second = where((other >= 0) & (person("parent_2_id", year) == 0), other, second)
    missing = (
        served & (other < 0) & (person("parent_2_id", year) == 0) & (counts[first] == 1)
    )
    if np.any(missing):
        _, candidate = medicaid_parent_indices(person, year)
        spouse = medicaid_established_spouse_indices(person, year)
        match = (
            missing
            & (candidate >= 0)
            & (counts[candidate] == 1)
            & (spouse[first] < 0)
            & (spouse[candidate] < 0)
        )
        second = where(match, candidate, second)
    for parent in (first, second):
        parent_age = where(certified, protected_age[parent], age[parent])
        pupil = (parent_age < limit) & (k12[parent] | ~answered[parent])
        parents_ok = parents_ok & (
            (parent < 0) | covered[parent] | pupil | parent_plan[parent]
        )
    with_license = (both & parents_ok) | parent_plan
    without_license = (result & parents_ok) | parent_plan
    return (
        where(served, where(has_license, with_license, without_license), result)
        | waiver
    )


def _resident_parent(person, year, served, teen, counts):
    """Match one outstanding child to one resident, independent of marriage."""
    open_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    candidate = np.full(person.count, -1)
    missing = served & open_slot & (counts[teen] > 0)
    if not np.any(missing):
        return candidate

    linked = linked_child_count(person, year)
    missing &= counts[teen] == linked[teen]
    remaining = counts - linked
    first, second = co_resident_parent_indices(person, year)
    age = person("age", year)
    row = np.arange(person.count)
    possible = np.zeros(person.count, dtype=int)
    # Even a person with no parent IDs can explain the count. A nonzero
    # absent-parent ID reserves its slot, and named children already count.
    for child in household_member_indices(person):
        possible += (
            (child >= 0)
            & open_slot[child]
            & (age[child] < age)
            & (first[child] != row)
            & (second[child] != row)
        )
    unique = (remaining == 1) & (possible == 1)
    matches = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        match = (
            missing
            & (member >= 0)
            & (member != teen)
            & unique[member]
            & (age[member] > age)
        )
        candidate = where(match, member, candidate)
        matches += match
    return where(matches == 1, candidate, -1)


def _ordinary_activity(spm_unit, period, child, minor, parameters=None):
    # MS 400 series: the applicant, every other required adult and minor
    # parents must be in an approved Purpose of Care activity. MS 216.1 lists
    # a child's parents and stepparents, a minor parent's major parents, and
    # a guardian or designated relative caregiver and their spouses, not
    # every adult at the address. parent_1_id and parent_2_id name parents,
    # whoever claims the child, and the Medicaid helper adds a lone linked
    # parent's established spouse as the stepparent. A child or minor parent
    # with no linked parent in the unit falls to the head and spouse of their
    # tax unit. So without ids a parent who doesn't claim the child isn't
    # checked, and an adult who shares the child's tax unit is, because that
    # tax unit reads its second adult as a spouse. The stepparent step takes
    # the same reading, so a second adult in a linked parent's tax unit is
    # required unless marked a dependent or linked to that parent by parent
    # ids. MS 216.1 also lists a parent's domestic partner, whom this reaches
    # only through a shared tax unit or the cohabiting spouses flag.
    #   - POC 420 (working) needs monetary compensation and sets no minimum
    #     hours, so earnings stand in for it. A self-employment loss still
    #     counts: MS 306.37 asks for an enterprise for gain.
    #   - POC 450 (student) needs six or more credit hours at an accredited
    #     college, which every full-time college student meets. We don't
    #     track credit hours, so part-time students use the input below.
    #     MS 450.1 has minor parents attend school for a diploma or GED. We
    #     don't track diplomas, so a minor parent who works also passes.
    #   - POC 470 (disability) requires someone else to care for the child
    #     outside child care hours. A disabled caretaker is covered when
    #     another caretaker works or studies. When the someone else is any
    #     other adult at home, MS 470 still applies, and the input below
    #     covers that case.
    #   - meets_ccdf_activity_test covers what we don't model individually:
    #     POC 430 (job search), POC 460 (training), and the student and
    #     disability cases above that fall outside these proxies.
    #   - is_tanf_enrolled covers POC 410 (TANF NEON referrals); using the
    #     enrollment input rather than computed TANF eligibility breaks the
    #     CCDP <-> TANF circular dependency.
    #   - is_homeless covers POC 440 (Homeless Self-Sufficiency Plan), a
    #     need-for-care reason that belongs inside the activity test.
    # We don't track activity-hour verification or overlapping two-parent
    # schedules at the moment (MS 400 series), nor the job-search 90-day or
    # student/job-search funding-availability limits. Annual earnings mark
    # a caretaker as working in every month of the year.
    person = spm_unit.members
    parents = medicaid_parent_indices(person, period.this_year)
    unit = spm_unit.members_entity_id
    # MS 216.4.3.1: a foster teenager's own child is served with them, so a
    # placed minor parent counts here only if one of these children names them.
    named = np.zeros(person.count, dtype=bool)
    for parent in parents:
        linked = child & (parent >= 0) & (unit[parent] == unit)
        named[parent[linked]] = True
    placed = person("nv_ccdp_protective_care_group", period) > 0
    minor_parent = _minor_parents(person, period, minor) & (~placed | named)
    needs_parent = child | minor_parent
    is_linked_parent = np.zeros(person.count, dtype=bool)
    has_linked_parent = np.zeros(person.count, dtype=bool)
    for parent in parents:
        linked = needs_parent & (parent >= 0) & (unit[parent] == unit)
        is_linked_parent[parent[linked]] = True
        has_linked_parent[linked] = True
    is_claimant = person.tax_unit.any(needs_parent & ~has_linked_parent) & (
        person("is_tax_unit_head_or_spouse", period.this_year)
    )
    is_caretaker = is_linked_parent | is_claimant | minor_parent
    active, covered = _activity_status(person, period, minor_parent)
    if parameters is not None:
        # MS 450.1: for the foster teenager's child, a parent in this
        # unit gets the same school default as one in another unit.
        year = period.this_year
        school = person("is_in_k12_school", year) | ~reported(
            person, "is_in_k12_school", year
        )
        pupil = named & school & foster_parent_is_minor(person, period, parameters)
        active |= pupil
        covered |= pupil
    modeled = spm_unit.any(is_caretaker & active) & ~spm_unit.any(
        is_caretaker & ~covered
    )
    return modeled | _unit_activity(spm_unit, period)


def _minor_parents(person, period, minor):
    year = period.this_year
    # An is_parent entry in one home blanks it in the others. The links stay.
    parent = person("is_parent", year) | (linked_child_count(person, year) > 0)
    return minor & parent


def _activity_status(person, period, minor_parent):
    year = period.this_year
    working = (person("employment_income", year) > 0) | (
        person("self_employment_income", year) != 0
    )
    student = person("is_full_time_college_student", year)
    in_school = minor_parent & person("is_in_k12_school", year)
    active = working | student | in_school
    return active, active | person("is_disabled", year)


def _unit_activity(spm_unit, period):
    return (
        spm_unit("meets_ccdf_activity_test", period.this_year)
        | spm_unit("is_tanf_enrolled", period)
        | spm_unit.household("is_homeless", period.this_year)
    )
