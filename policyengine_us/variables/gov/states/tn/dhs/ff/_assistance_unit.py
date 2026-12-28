from policyengine_us.model_api import *


def receives_ssi(person, period):
    return (person("ssi", period) > 0) | person("receives_ssi", period)


def assistance_unit_size(spm_unit, period):
    size = spm_unit("spm_unit_size", period.this_year)
    size = where(size == 0, spm_unit.nb_persons(), size)
    excluded = ~spm_unit.members("tn_ff_is_assistance_unit_member", period)
    # Empty groups fail eligibility, but vectorized lookups still need a valid key.
    return max_(1, size - spm_unit.sum(excluded).astype(int))


def is_caretaker(person, period, parameters):
    year = period.this_year
    student = person("is_in_secondary_school", year)
    if parameters.gov.hhs.tanf.cash.eligibility.age_limit.non_student(period) is None:
        # The federal age limits start in July 2010 in the model, and the
        # payment standards in November 2008.
        limit = parameters.gov.states.tn.dhs.ff.secondary_student_age_limit(period)
        if limit is not None:
            student = student & (person("age", year) <= limit)
        adult = person("is_adult", year) & ~student
    else:
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        adult = person("age", year) >= where(
            student, age_limit.student, age_limit.non_student
        )
    parent = person("is_parent", year) & adult
    # Identify parents before exclusions so an excluded parent does not
    # transfer caretaker status to a different adult in the same unit.
    return parent | (adult & ~person.spm_unit.any(parent))
