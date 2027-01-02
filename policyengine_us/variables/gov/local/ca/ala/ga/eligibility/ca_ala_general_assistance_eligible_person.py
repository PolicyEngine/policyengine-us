from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.local.ca.ala.ga._case import spouse_in_case
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.ca.cdss.state_supplement._ca_state_supplement_rates import (
    ca_in_title_xix_facility,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)


def aid_for_other_children(person, year, minor):
    # A missing link leaves open the possibility that the pupil is a parent.
    unit = person.spm_unit.reference_entity.members_entity_id
    linked = np.zeros(person.count, dtype=bool)
    parent = np.zeros(person.count, dtype=bool)
    linked_children = np.zeros(person.count, dtype=int)
    for index in co_resident_parent_indices(person, year):
        resident = index >= 0
        np.add.at(linked_children, index[resident], 1)
        known = minor & resident
        known[resident] &= unit[index[resident]] == unit[resident]
        linked |= known
        parent[index[known]] = True
    parent |= person("own_children_in_household", year) > linked_children
    return person.spm_unit.any(minor) & ~person.spm_unit.any(minor & ~linked) & ~parent


def supported_by_calworks(person, period, parameters):
    # GA Regulations 9-1-1.1. The monthly grant is before take-up, and
    # a positive yearly total alone need not mean a payment this month.
    year = period.this_year
    if period.start.year < FIRST_MODELED_YEAR:
        return np.zeros(person.count, dtype=bool)
    revised = parameters(
        period
    ).gov.local.ca.ala.general_assistance.january_2019_rules_apply
    annual = person.spm_unit("tanf", year).astype(np.float64)
    paid = person.spm_unit("takes_up_tanf_if_eligible", year) & (annual > 0)
    grant = "ca_tanf_payable_grant"
    annual_entry = any(
        has_input_for_period(person.simulation, name, year)
        for name in ("tanf", "tanf_if_takes_up", "ca_tanf")
    )
    if not annual_entry:
        paid = paid & (person.spm_unit(grant, period) > 0)
    elif revised:
        # Only a reconciled schedule establishes that blank months were unpaid.
        entered_total = np.zeros(person.count)
        entered_payment = np.zeros(person.count, dtype=bool)
        for month in year.get_subperiods(MONTH):
            if has_input_for_period(person.simulation, grant, month):
                cents = np.rint(person.spm_unit(grant, month).astype(np.float64) * 100)
                entered_total += cents
                if month == period:
                    entered_payment = cents > 0
        matches = (entered_total > 0) & (entered_total == np.rint(annual * 100))
        paid = paid & (~matches | entered_payment)

    # 45 CFR 260.30. Secondary attendance implies full time unless
    # this pupil answered false. Core fills other pupils' blanks with false.
    limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age_in_month", period)
    in_school = person("is_in_secondary_school", year)
    adult = age >= limits.non_student
    child = ~adult | ((age < limits.student) & in_school)
    if revised and has_input_for_period(
        person.simulation, "is_full_time_student", year
    ):
        part_time = entered_by_person(person, "is_full_time_student", year) & ~person(
            "is_full_time_student", year
        )
        spouse = spouse_in_case(person, period)
        adult_spouse = (spouse >= 0) & adult[spouse]
        other_adult = person.spm_unit.sum(adult) > (1 + adult_spouse)
        child = child & ~(
            adult
            & part_time
            & other_adult
            & ~person("is_pregnant", year)
            & aid_for_other_children(person, year, ~adult)
        )
    # When another adult lives here, the oldest filer is only a guess.
    # Parent IDs can establish the caretaker even with a housemate.
    _, _, _, possible_parent = parent_roles(person, year, parameters)
    ambiguous = person.spm_unit.any(possible_parent) & person.spm_unit(
        "ca_tanf_has_other_adult", year
    )
    caretaker = (
        person("ca_tanf_parent_or_spouse", year)
        & person.spm_unit.any(child)
        & ~ambiguous
    )
    return (
        paid
        & person("ca_tanf_is_assistance_unit_member", year)
        & person("ca_tanf_immigration_status_eligible_person", year)
        & (child | caretaker)
    )


def capi_spouse_without_schedule(person, period):
    """Keep the single grant for the other spouse when only a total is known."""
    year = period.this_year
    unit = person.spm_unit.reference_entity
    total_only = reported(unit, "ca_capi", year)
    if not np.any(total_only):
        return unit.project(total_only)
    candidate = unit.project(total_only & (unit("ca_capi", year) > 0)) & (
        spouse_in_case(person, period) >= 0
    )
    if not np.any(candidate):
        return candidate
    # The annual total cannot distinguish a few large payments from
    # smaller payments throughout the year (GA 9-5-1.2). Retain the
    # full-year recipient exclusion only for this ambiguous couple.
    # A personal payment in a different home can suppress calculated
    # payments for the entire month. Identify the sole possible recipient
    # from eligibility, independently of the other home's payment history.
    status = person("immigration_status", year)
    recipient = person("ca_capi_eligible_person", year) & (
        status != status.possible_values.UNDOCUMENTED
    )
    for month in year.get_subperiods(MONTH):
        candidate &= ~person.spm_unit.any(
            reported(person, "ca_capi_person", month)
            | (reported(person, "monthly_age", month) & recipient)
        )
    return candidate & recipient & (person.spm_unit.sum(recipient) == 1)


class ca_ala_general_assistance_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Alameda County General Assistance"
    definition_period = MONTH
    defined_for = "in_ala"
    reference = (
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=19",
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=22",
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=29",
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=30",
    )

    def formula(person, period, parameters):
        age_eligible = person("ca_ala_general_assistance_age_eligible", period)
        personal_property_eligible = person(
            "ca_ala_general_assistance_personal_property_eligible", period
        )
        immigration_status_eligible = person(
            "ca_ala_general_assistance_immigration_status_eligible", period
        )
        receives_ssi_or_ssp = (
            (person("ssi", period) > 0)
            | person("receives_ssi", period)
            | (person("ca_state_supplement_person", period) > 0)
        )
        # Every legal adult can apply (GA Regulations 9-3-4.1), also a grown child
        # on a parent's return. Entering false for a head or spouse bars them.
        year = period.this_year
        # An inferred tax spouse can have a separate GA case (9-4-3.1).
        is_filer = person("is_tax_unit_head", year) | (
            person("is_tax_unit_spouse", year) & (spouse_in_case(person, period) >= 0)
        )
        can_apply = person("is_tax_unit_head_or_spouse", year) | ~is_filer
        capi_resident = ca_in_title_xix_facility(person, period) & person(
            "ca_capi_eligible_person", year
        )
        return (
            age_eligible
            & personal_property_eligible
            & immigration_status_eligible
            # GA Regulations 9-3-2.6 excludes "SSI/SSP recipients".
            # Applicants must pursue CAPI (9-1-8.14, 9-5-1.56). Count it
            # for both spouses (9-4-1.1) and deny aid when income exceeds
            # the maximum grant (9-5-1.6).
            & ~receives_ssi_or_ssp
            # GA Regulations 9-3-5.5 excludes inpatients of medical institutions
            & ~capi_resident
            & ~capi_spouse_without_schedule(person, period)
            & ~supported_by_calworks(person, period, parameters)
            & can_apply
        )
