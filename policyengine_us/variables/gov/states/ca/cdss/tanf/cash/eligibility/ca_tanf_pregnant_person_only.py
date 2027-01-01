from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def others_needs_count(spm_unit, year, parameters):
    """Whether to count another adult's needs in the family maximum.

    MPP 44-133.51 and .514 count the needs of an unborn child's father only
    if he has income. Section .521 adds people who would be eligible but for
    their status, and MPP 82-832.1(c) excludes him whatever his status.
    """
    totals = (
        "ca_tanf_earned_income",
        "ca_tanf_db_unearned_income",
        "ca_tanf_other_unearned_income",
        "ca_tanf_countable_income_recipient",
    )
    system = spm_unit.simulation.tax_benefit_system
    # A family total doesn't identify whose income it is.
    only_total = sum(
        reported(spm_unit, name, year) | reform_changed_variable(system, name, year)
        for name in totals
    )
    person = spm_unit.members
    expecting = person("is_pregnant", year) & person(
        "ca_tanf_immigration_status_eligible_person", year
    )
    other = person("ca_tanf_is_assistance_unit_member", year) & ~expecting
    p = parameters(year).gov.states.ca.cdss.tanf.cash.income.sources
    sources = [*p.earned, *p.db_unearned, *p.other_unearned, *p.pension]
    # A business loss doesn't offset other income (MPP 44-113.212).
    has_income = sum(
        add(person, year, [source]) > 0
        for source in ("ca_tanf_earned_income_person", *sources)
    )
    return (only_total > 0) | spm_unit.any(other & (has_income > 0))


class ca_tanf_pregnant_person_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "CalWORKs unit is one pregnant person in a home without a child"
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
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=38",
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
