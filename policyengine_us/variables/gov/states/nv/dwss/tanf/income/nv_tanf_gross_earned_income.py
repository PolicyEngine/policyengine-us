from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


# Without an entry, somebody at least this many years older than the youngest child
# is taken for a grandparent or another relative. An imputation, not a policy rule.
RELATIVE_AGE_GAP = 45


class NVTANFSupportStatus(Enum):
    UNSPECIFIED = "Unspecified"
    OUTSIDE_NO_DUTY = "Outside the case with no support duty"
    OBLIGATED_PARENT = "Parent with a support duty"


class nv_tanf_support_status(Variable):
    value_type = Enum
    possible_values = NVTANFSupportStatus
    default_value = NVTANFSupportStatus.UNSPECIFIED
    entity = Person
    label = "Nevada TANF monthly support determination"
    definition_period = MONTH
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=3"
    documentation = (
        "Use OUTSIDE_NO_DUTY or OBLIGATED_PARENT when parent IDs are incomplete. "
        "A linked parent retains the duty. UNSPECIFIED preserves the ordinary "
        "wage treatment when the relationship is unclear. Do not use "
        "OUTSIDE_NO_DUTY for a stepparent whose income A-640.7 deems to "
        "the case or for a parent of a minor parent."
    )


class nv_tanf_is_obligated_parent(Variable):
    value_type = bool
    entity = Person
    label = "Parent responsible for a Nevada TANF dependent child"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=3"

    def formula_2025_08_01(person, period, parameters):
        return nv_tanf_identified_parent(person, period)


def nv_tanf_identified_parent(person, period):
    child = person("nv_tanf_is_dependent_child", period)
    # A named parent retains the duty even if the determination differs.
    linked = is_parent_of_child_in_spm_unit(
        person, period, child & has_parent_ids(person, period.this_year)
    )
    status = person("nv_tanf_support_status", period)
    determined = status == NVTANFSupportStatus.OBLIGATED_PARENT
    unspecified = status == NVTANFSupportStatus.UNSPECIFIED
    inferred = _parent_by_count(person, period, child)
    return linked | determined | (unspecified & inferred)


def _parent_by_count(person, period, child):
    year = period.this_year
    count = person("own_children_in_household", year)
    if not (count > 0).any():
        return np.zeros(person.count, dtype=bool)
    remaining = count - linked_child_count(person, period)
    # A named absent parent is not a blank slot.
    blank = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    first, second = co_resident_parent_indices(person, period)
    index = np.arange(person.count)
    unit = person.spm_unit.reference_entity.members_entity_id
    marriage = person.marital_unit.reference_entity.members_entity_id
    couple = person.marital_unit.nb_persons() == 2
    age = person("age", year)
    open_child = np.zeros(person.count, dtype=bool)
    alternatives = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        named = (first[member] == index) | (second[member] == index)
        unlinked = (member >= 0) & (member != index) & ~named
        dependent = child[member] & (unit[member] == unit)
        open_child |= unlinked & dependent & blank[member]
        # A grown child or a child in another case can explain the count.
        younger = age - age[member] >= PARENT_AGE_GAP
        spouse = couple & (marriage[member] == marriage)
        alternatives += unlinked & younger & ~dependent & ~spouse
    return open_child & (remaining > alternatives)


class nv_tanf_exclude_outside_earnings(Variable):
    value_type = bool
    entity = Person
    label = "Exclude Nevada TANF earnings of an outside adult without a support duty"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=3"
    documentation = (
        "Exclude both wages and other income from the regular TANF budget. "
        "From the August 2025 A-600 edition, infer an outside grandparent only "
        "when a parent names them, every dependent child names two distinct "
        "parents and the grandparent is outside the assistance unit."
    )

    def formula_2025_08_01(person, period, parameters):
        year = period.this_year
        child = person("nv_tanf_is_dependent_child", period)
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        complete = (first != 0) & (second != 0) & (first != second)
        parent = person("nv_tanf_is_obligated_parent", period)
        grandparent = is_parent_of_child_in_spm_unit(
            person, period, parent & has_parent_ids(person, year)
        )
        outside = (
            grandparent
            & ~person("nv_tanf_is_assistance_unit_member", period)
            & person.spm_unit.any(child)
            & ~person.spm_unit.any(child & ~complete)
        )
        status = person("nv_tanf_support_status", period)
        determined = status == NVTANFSupportStatus.OUTSIDE_NO_DUTY
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        adult = each_age_in_month(person, period) >= adult_age
        return adult & ~child & ~parent & (outside | determined)


def nv_tanf_ssi_amount(person, period):
    """Keep each person's SSI entry, including zero, or model their payment."""
    amount = person("ssi", period)
    entered = reported(person, "ssi", period)
    if entered.all() or not entered.any():
        return amount
    # With mixed entries Core skips ssi.formula. Apply its take-up condition
    # and replacement rule to the people who did not enter an amount.
    takes_up = person("takes_up_ssi_if_eligible", period.this_year)
    replaced = person("ny_safety_net_assistance_replaces_ssi", period)
    modeled = where(takes_up & ~replaced, person("ssi_if_takes_up", period), 0)
    return where(entered, amount, modeled)


def nv_tanf_is_child(person, period, parameters):
    # A-323: presume full-time attendance unless the pupil reports otherwise.
    year = period.this_year
    full_time = where(
        reported(person, "is_full_time_student", year),
        person("is_full_time_student", year),
        True,
    )
    pupil = (
        person("is_in_secondary_school", year) | person("is_in_k12_school", year)
    ) & full_time
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    # Another home's entry for age_in_month leaves everybody else at zero.
    age = each_age_in_month(person, period)
    return age < where(pupil, limit.student, limit.non_student)


def nv_tanf_reports_no_children(person, period):
    year = period.this_year
    return reported(person, "own_children_in_household", year) & (
        person("own_children_in_household", year) == 0
    )


class nv_tanf_is_january_payee(Variable):
    value_type = bool
    entity = Person
    label = "Nevada TANF relative treated as a payee if SSI starts in January"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=6"

    def formula_2024_11_01(person, period, parameters):
        if period.start.month != 1:
            return np.zeros(person.count, dtype=bool)
        return _january_payee(person, period, parameters)


def _january_payee(person, period, parameters):
    # A-332(1b): a relative on SSI is only the payee, even at first payment.
    child = nv_tanf_is_child(person, period, parameters)
    year = period.this_year
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    complete = (first != 0) & (second != 0) & (first != second)
    linked = is_parent_of_child_in_spm_unit(person, period, child & complete)
    absent = ~person.spm_unit.any((child & ~complete) | linked)
    by_ids = absent & nv_tanf_reports_no_children(person, period)

    # Keep the existing age fallback for children under 18.
    age = each_age_in_month(person, period)
    youngest = person.spm_unit.min(where(age < 18, age, np.inf))
    status = person("nv_tanf_support_status", period)
    outside = status == NVTANFSupportStatus.OUTSIDE_NO_DUTY
    unspecified = status == NVTANFSupportStatus.UNSPECIFIED
    by_age = age - youngest >= RELATIVE_AGE_GAP
    adult = ~child & person.spm_unit.any(child)
    return (
        adult
        & ~nv_tanf_identified_parent(person, period)
        & (outside | (unspecified & (by_age | by_ids)))
    )


def nv_tanf_on_ssi(person, period):
    # A-323 and A-332, item 5, edition of November 2024.
    if period.start < (2024, 11, 1):
        return np.zeros(person.count, dtype=bool)
    on_ssi = where(
        reported(person, "receives_ssi", period),
        person("receives_ssi", period),
        nv_tanf_ssi_amount(person, period) > 0,
    )
    # A-332, item 5: "ineligibility begins the first month following the recipient's
    # actual receipt of the SSI payment", so the month of the first payment counts.
    month = period.last_month
    paid_before = person("receives_ssi", month)
    if period.start.month == 1:
        # An explicit December receipt flag wins even for a payee.
        return on_ssi & where(
            reported(person, "receives_ssi", month),
            paid_before,
            ~reported(person, "ssi", month)
            | (nv_tanf_ssi_amount(person, month) > 0)
            | person("nv_tanf_is_january_payee", period),
        )
    return on_ssi & where(
        reported(person, "receives_ssi", month),
        paid_before,
        nv_tanf_ssi_amount(person, month) > 0,
    )


class nv_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Nevada TANF gross earned income after the student exemption"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/tanf/TANF_State_Plan_FINAL__Effective_12.31.20.pdf#page=17",
        # PDF pages 16-17, 44, 50
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-a-700-income.pdf#page=16",
    )
    defined_for = StateCode.NV

    def formula(person, period, parameters):
        return nv_tanf_earnings_without_business_losses(person, period)

    def formula_2020_12_31(person, period, parameters):
        p = parameters(period).gov.states.nv.dwss.tanf.income
        year = period.this_year
        minor_student = person("nv_tanf_is_dependent_child", period) & person(
            "is_full_time_student", year
        )

        # The window starts with the first month of assistance in the year.
        # With no reported prior enrollment, start it in the month evaluated.
        window_elapsed = False
        for offset in range(period.start.month - p.student_earnings_exemption_months):
            month = year.first_month.offset(offset, MONTH)
            window_elapsed = window_elapsed | person.spm_unit("is_tanf_enrolled", month)

        exempt = minor_student & np.logical_not(window_elapsed)
        earnings = nv_tanf_earnings_without_business_losses(person, period)
        outside = person("nv_tanf_exclude_outside_earnings", period)
        return where(exempt | outside | nv_tanf_on_ssi(person, period), 0, earnings)


def nv_tanf_earnings_without_business_losses(person, period):
    earnings = person("tanf_gross_earned_income", period)
    simulation = person.simulation
    holder = simulation.get_holder("tanf_gross_earned_income")
    if period in holder.get_input_periods(simulation.branch_name):
        return max_(earnings, 0)

    # The federal TANF aggregate includes these signed nonfarm amounts.
    business_losses = min_(person("self_employment_income_before_lsr", period), 0)
    business_losses += min_(person("sstb_self_employment_income_before_lsr", period), 0)
    return max_(earnings - business_losses, 0)
