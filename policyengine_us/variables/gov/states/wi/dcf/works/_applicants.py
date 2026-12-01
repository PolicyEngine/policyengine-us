from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
)


def custodial_applicants(person, period, parameters):
    year = period.this_year
    custodial = person("wi_works_custodial_parent", period)
    use_claimant = ~household_has_parent_ids(person, year) & ~person.spm_unit.any(
        custodial
    )
    age_limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    in_school = person("is_in_secondary_school", period)
    child = person("age", year) < where(
        in_school, age_limits.student, age_limits.non_student
    )
    dependent_child = child & person("is_tax_unit_dependent", year)
    claimant = person.tax_unit.any(dependent_child) & person(
        "is_tax_unit_head_or_spouse", year
    )
    return where(use_claimant, claimant, custodial)


def applicant_status(person, period):
    citizen_or_qualified_immigrant = person(
        "is_citizen_or_legal_immigrant", period.this_year
    )
    on_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    qualified = (
        person("is_adult", period.this_year) & citizen_or_qualified_immigrant & ~on_ssi
    )
    return citizen_or_qualified_immigrant, on_ssi, qualified


def arp_applicants(person, period, placement, qualified):
    pregnancy_month = person("current_pregnancy_month", period)
    threshold = getattr(placement, "arp_pregnancy_month_threshold", np.inf)
    late_pregnancy = person("is_pregnant", period) & (pregnancy_month >= threshold)
    has_spouse = person.tax_unit.any(person("is_tax_unit_spouse", period.this_year))
    return late_pregnancy, late_pregnancy & qualified & ~has_spouse
