from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_maximum_payment import (
    is_set_directly,
)


def others_needs_count(spm_unit, year, parameters):
    """Whether to count another adult's needs in the family maximum.

    MPP 44-133.51 and .521 count an excluded parent's needs alongside
    income and include an immigration-ineligible spouse even without income.
    """
    totals = (
        "ca_tanf_earned_income",
        "ca_tanf_db_unearned_income",
        "ca_tanf_other_unearned_income",
        "ca_tanf_countable_income_recipient",
    )
    if any(is_set_directly(spm_unit, year, name) for name in totals):
        # A family total doesn't identify whose income it is.
        return spm_unit.filled_array(True)
    person = spm_unit.members
    other = person("ca_tanf_is_assistance_unit_member", year) & ~person(
        "is_pregnant", year
    )
    p = parameters(year).gov.states.ca.cdss.tanf.cash.income.sources
    unearned = [*p.db_unearned, *p.other_unearned, *p.pension]
    income = add(person, year, ["ca_tanf_earned_income_person", *unearned])
    eligible = person("ca_tanf_immigration_status_eligible_person", year)
    return spm_unit.any(other & ((income > 0) | ~eligible))


class ca_tanf_pregnant_person_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "CalWORKs unit is one pregnant person without an eligible child"
    documentation = (
        "In a home without a child and with exactly one pregnant person who "
        "qualifies for CalWORKs, that person forms a one-person assistance unit."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=25",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=53",
    )

    # First full year after the July and October 2014 manual revisions.
    def formula_2015_01_01(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        in_school = person("is_in_secondary_school", period)
        child = person("age", period) < where(in_school, p.student, p.non_student)
        pregnant = person("is_pregnant", period)
        aided = (
            pregnant
            & person("ca_tanf_is_assistance_unit_member", period)
            & person("ca_tanf_immigration_status_eligible_person", period)
        )
        return (
            ~spm_unit.any(child) & (spm_unit.sum(pregnant) == 1) & spm_unit.any(aided)
        )
