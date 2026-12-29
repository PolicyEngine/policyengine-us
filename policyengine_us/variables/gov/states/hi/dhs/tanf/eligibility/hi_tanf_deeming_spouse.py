from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._ssi import receives_ssi
from policyengine_us.variables.gov.states.hi.dhs.tanf._home import count_at_home


class hi_tanf_deeming_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Spouse whose income is deemed to a Hawaii TANF pregnancy-only unit"
    definition_period = MONTH
    # HAR 17-656.1-17(a) and (e).
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=19",
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=20",
    )
    defined_for = StateCode.HI
    documentation = (
        "The marital unit stands for a legal marriage. Unmarried adults need "
        "separate marital units."
    )

    def formula_2009_07_01(person, period, parameters):
        applicant = pregnancy_member(person, period)
        resident = count_at_home(person, applicant, person.marital_unit) > 0
        # Preserve the same-unit proxy. Sharing an address and an inferred
        # age pairing alone do not establish marriage across poverty units.
        same_unit = person.spm_unit("hi_tanf_pregnancy_only", period)
        inferred = person.marital_unit("is_couple_inferred_from_ages", period.this_year)
        return (
            resident
            & (same_unit | ~inferred)
            & ~applicant
            & ~receives_ssi(person, period)
        )

    def formula(person, period, parameters):
        in_unit = person("hi_tanf_unit_member", period)
        same_unit = person.spm_unit("hi_tanf_pregnancy_only", period)
        resident_spouse = count_at_home(person, in_unit, person.marital_unit) > 0
        return ~in_unit & same_unit & resident_spouse & ~receives_ssi(person, period)


def pregnancy_member(person, period):
    return person.spm_unit("hi_tanf_pregnancy_only", period) & person(
        "hi_tanf_unit_member", period
    )


def spouse_income_for_applicant(spm_unit, period, income):
    """HAR 17-676-45(a)-(d). Route only to the spouse's own applicant."""
    person = spm_unit.members
    spouse_income = income * person("hi_tanf_deeming_spouse", period)
    if period.start < (2009, 7, 1):
        return spm_unit.sum(spouse_income)
    at_home = count_at_home(person, spouse_income, person.marital_unit)
    return spm_unit.sum(pregnancy_member(person, period) * at_home)
