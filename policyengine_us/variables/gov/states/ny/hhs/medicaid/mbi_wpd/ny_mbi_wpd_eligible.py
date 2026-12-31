from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ny.hhs.medicaid.mbi_wpd._ny_mbi_wpd_budget import (
    basic_disability,
)


class ny_mbi_wpd_eligible(Variable):
    value_type = bool
    entity = Person
    label = "New York Medicaid Buy-In Program for Working People with Disabilities eligibility"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        # PDF pages 8-9
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/04adm-5.pdf#page=8",
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/10adm-2.pdf#page=2",
        # PDF pages 2,5-7
        "https://healthweb-back.health.ny.gov/health_care/medicaid/program/buy_in/docs/working_people_with_disabilities.pdf#page=2",
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/gis/26ma05_att1.pdf#page=2",
    )

    def formula(person, period, parameters):
        gov = parameters(period).gov
        p = gov.states.ny.hhs.medicaid.mbi_wpd
        year = period.this_year
        age = person("age_in_month", period)
        # An enrollee keeps the Buy-In through the month they turn 65. Without a
        # birth month the annual age applies all year.
        turning_month = person("social_security_birth_month", year)
        age_eligible = (age >= p.minimum_age) & (
            age - (period.start.month <= turning_month) < p.age_limit
        )
        # Self-employment counts even without a profit. The Medical Improvement
        # group and approved months without work aren't modeled.
        working = (person("ny_mbi_wpd_earned_income", period) > 0) | person(
            "is_self_employed", year
        )
        candidate = age_eligible & basic_disability(person, period) & working
        if not candidate.any():
            return False
        limits = gov.hhs.medicaid.eligibility.categories.senior_or_disabled.assets.limit
        married = _ssi_spouse_index(person, year) >= 0
        resource_limit = where(married, limits.couple.NY, limits.individual.NY)
        income = person("ny_mbi_wpd_countable_income", period)
        resources = person("ny_mbi_wpd_countable_resources", period)
        return (
            candidate
            & person("is_medicaid_immigration_status_eligible", year)
            & (income <= person("ny_mbi_wpd_income_limit", period))
            & (resources <= resource_limit)
        )
