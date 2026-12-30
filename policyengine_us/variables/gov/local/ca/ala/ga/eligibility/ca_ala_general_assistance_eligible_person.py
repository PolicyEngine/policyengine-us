from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.local.ca.ala.ga._case import spouse_in_case
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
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
    # A supplied annual amount replaces the computed monthly schedule.
    if not any(
        has_input_for_period(person.simulation, name, year)
        for name in ("tanf", "tanf_if_takes_up", "ca_tanf")
    ):
        paid = paid & (person.spm_unit("ca_tanf_payable_grant", period) > 0)

    # The assistance unit can also count an unrelated adult or older child.
    limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    in_school = person("is_in_secondary_school", year)
    child = person("age_in_month", period) < where(
        in_school, limits.student, limits.non_student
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


class ca_ala_general_assistance_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Alameda County General Assistance"
    definition_period = MONTH
    defined_for = "in_ala"
    reference = (
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=19",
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
        return (
            age_eligible
            & personal_property_eligible
            & immigration_status_eligible
            & ~receives_ssi_or_ssp
            & ~person("ca_tanf_receives_capi", year)
            & ~supported_by_calworks(person, period, parameters)
            & can_apply
        )
