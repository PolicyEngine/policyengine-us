from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_age import (
    age_in_tafi_month,
)
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_caretaker_status import (
    has_tafi_caretaker,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


def _meets_other_requirements(spm_unit, period):
    # Immigration eligibility uses the federal baseline (archived IDAPA 16.03.08.131).
    immigration_eligible = (
        add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
    )
    resources_eligible = spm_unit("id_tafi_resources_eligible", period)
    income_eligible = spm_unit("id_tafi_grant_standard", period) > 0
    return immigration_eligible & resources_eligible & income_eligible


def _dependent_child(spm_unit, period, age_limit):
    age = age_in_tafi_month(spm_unit.members, period)
    caretaker = has_tafi_caretaker(spm_unit.members, period, age, age_limit)
    return (age >= 0) & (age < age_limit) & caretaker


def _pregnant_and_medically_unable_to_work(spm_unit, period):
    pregnant = spm_unit.members("is_pregnant", period.this_year)
    medically_unable = spm_unit.members("id_tafi_medically_unable_to_work", period)
    return pregnant & medically_unable


def _aabd_members(person, period, children, pregnancy, age_limit):
    # Section 101. Keep the full applying unit if any qualifying child
    # could depend on a caretaker relative instead of a resident parent.
    first, second = co_resident_parent_indices(person, period.this_year)
    units = person.spm_unit.reference_entity.members_entity_id
    linked = ((first >= 0) & (units[first] == units)) | (
        (second >= 0) & (units[second] == units)
    )
    resolved = person.spm_unit.any(children) & ~person.spm_unit.any(children & ~linked)
    parent = is_parent_of_child_in_spm_unit(person, period.this_year, children)
    # A child who names one parent may live with the other one, too.
    year = period.this_year
    one_id = (person("parent_1_id", year) != 0) ^ (person("parent_2_id", year) != 0)
    parent |= person.spm_unit.any(children & one_id) & (
        person("own_children_in_household", year) > linked_child_count(person, year)
    )
    spouse = (
        (person.marital_unit.nb_persons() == 2)
        & (person.marital_unit.min(units) == person.marital_unit.max(units))
        & person.marital_unit.any(parent)
    )
    minor = age_in_tafi_month(person, period) < age_limit
    return ~resolved | minor | parent | spouse | pregnancy


class id_tafi_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Idaho TAFI eligible"
    definition_period = MONTH
    reference = (
        # 2021 archive §§ 010, 125, 127, PDF pages 6 and 10
        "https://adminrules.idaho.gov/rules/2021%20Archive/16/160308.pdf#page=6",
        # 2025 archive §§ 010, 125, 127, 131, PDF pages 6 and 10–11
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=6",
        # Current §§ 100–101
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        return demographic_eligible & _meets_other_requirements(spm_unit, period)

    def formula_2021_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi.eligibility
        child = _dependent_child(spm_unit, period, p.dependent_child_age_limit)
        person = spm_unit.members
        married = (person.marital_unit.nb_persons() == 2) | person(
            "id_tafi_child_has_married", period
        )
        receives_ssi = spm_unit.members("ssi", period) > 0
        qualifying_child = child & ~married & ~receives_ssi

        months_until_due = spm_unit.members("id_tafi_months_until_due", period)
        has_other_children = person("id_tafi_has_other_children", period)
        qualifying_pregnancy = (
            _pregnant_and_medically_unable_to_work(spm_unit, period)
            & (months_until_due >= 0)
            & (months_until_due <= p.pregnancy_months_before_due)
            & ~has_other_children
        )
        # Section 113.02 allows a child TAFI or foster care, not both.
        foster_payment = person("id_tafi_receives_foster_care_payment", period)
        child_only = person("id_tafi_child_only_recipient", period)
        included = child_only | ~person.spm_unit.any(child_only)
        qualifying = (
            included & ~foster_payment & (qualifying_child | qualifying_pregnancy)
        )
        return spm_unit.any(qualifying) & _meets_other_requirements(spm_unit, period)

    def formula_2026_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi.eligibility
        child = _dependent_child(spm_unit, period, p.dependent_child_age_limit)
        pregnancy_month = spm_unit.members("current_pregnancy_month", period)
        qualifying_pregnancy = _pregnant_and_medically_unable_to_work(
            spm_unit, period
        ) & (pregnancy_month >= p.third_trimester_start_month)
        # Section 100.04 bars the household if a named child receives foster care.
        person = spm_unit.members
        child_only = person("id_tafi_child_only_recipient", period)
        included = child_only | ~person.spm_unit.any(child_only)
        foster_payment = person("id_tafi_receives_foster_care_payment", period)
        applicant = included & ~foster_payment
        qualifying = applicant & (child | qualifying_pregnancy)
        members = _aabd_members(
            person,
            period,
            applicant & child,
            qualifying_pregnancy,
            p.dependent_child_age_limit,
        )
        receives_aabd = spm_unit.any(
            included & members & (person("id_aabd", period) > 0)
        )
        return (
            spm_unit.any(qualifying)
            & ~spm_unit.any(child_only & foster_payment)
            & ~receives_aabd
            & _meets_other_requirements(spm_unit, period)
        )
