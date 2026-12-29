from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.local.ca.ala.ga._case import spouse_in_case
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)


def supported_by_calworks(person, period, parameters):
    # GA Regulations 9-1-1.1. The monthly grant is before take-up, and
    # a positive yearly total alone need not mean a payment this month.
    year = period.this_year
    if period.start.year < FIRST_MODELED_YEAR:
        return np.zeros(person.count, dtype=bool)
    paid = person.spm_unit("takes_up_tanf_if_eligible", year) & (
        person.spm_unit("tanf", year) > 0
    )
    grant = "ca_tanf_payable_grant"
    annual_entry = any(
        has_input_for_period(person.simulation, name, year)
        for name in ("tanf", "tanf_if_takes_up", "ca_tanf")
    )
    # A positive entered schedule identifies the paid months for this unit.
    # Never fill its gaps with computed grants, even without an annual entry.
    entered_total = np.zeros(person.count)
    entered_payment = np.zeros(person.count, dtype=bool)
    for month in year.get_subperiods(MONTH):
        if has_input_for_period(person.simulation, grant, month):
            amount = person.spm_unit(grant, month)
            entered_total += amount
            if month == period:
                entered_payment = amount > 0
    fallback = annual_entry or (person.spm_unit(grant, period) > 0)
    paid = paid & where(entered_total > 0, entered_payment, fallback)

    # 45 CFR 260.30. Secondary attendance implies full time unless
    # this pupil answered false. Core fills other pupils' blanks with false.
    limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age_in_month", period)
    in_school = person("is_in_secondary_school", year)
    full_time = person("is_full_time_student", year)
    if has_input_for_period(person.simulation, "is_full_time_student", year):
        full_time = full_time | ~entered_by_person(person, "is_full_time_student", year)
    adult = age >= limits.non_student
    spouse = spouse_in_case(person, period)
    adult_spouse = (spouse >= 0) & adult[spouse]
    # The pupil is already one of the adults. A spouse cannot be the
    # only other adult, but the pupil may still care for a younger child.
    other_adult = person.spm_unit.sum(adult) > (1 + adult_spouse)
    child = ~adult | ((age < limits.student) & in_school & full_time & other_adult)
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


class ca_ala_general_assistance_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Alameda County General Assistance"
    definition_period = MONTH
    defined_for = "in_ala"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=19"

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
        return (
            age_eligible
            & personal_property_eligible
            & immigration_status_eligible
            & ~receives_ssi_or_ssp
            & ~supported_by_calworks(person, period, parameters)
            & can_apply
        )
