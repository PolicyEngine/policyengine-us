from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ny.hhs.medicaid.mbi_wpd._ny_mbi_wpd_budget import (
    default_gross_pay,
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
        # PDF pages 8-12
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/04adm-5.pdf#page=8",
        # PDF pages 2-6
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
        final_month = (np.floor(age) == p.age_limit) & person(
            "ny_mbi_wpd_turns_age_limit_while_enrolled", period
        )
        age_eligible = (age >= p.minimum_age) & ((age < p.age_limit) | final_month)
        improved = person("ny_mbi_wpd_medically_improved", period)
        basic = basic_disability(person, period)
        candidate = age_eligible & (basic | improved)
        if not candidate.any():
            return False
        # Basic accepts documented self-employment even without a profit.
        # The stricter hours and wage floors apply only after medical improvement.
        pay = person("ny_mbi_wpd_gross_pay", period)
        pay_entered = person("ny_mbi_wpd_gross_pay_entered", period)
        if pay_entered.any():
            pay = where(pay_entered, pay, default_gross_pay(person, period))
        working = (pay > 0) | person("is_self_employed", year)
        hours = person("ny_mbi_wpd_hours_worked", period)
        # 10 OHIP/ADM-2 B.2 rounds a self-employed worker's gross
        # receipts per hour to the nearest cent before comparison.
        hours_entered = person("ny_mbi_wpd_hours_worked_entered", period)
        if hours_entered.any():
            hours = where(hours_entered, hours, person("monthly_hours_worked", year))
        hourly = pay / max_(hours, 1)
        rate = where(person("is_self_employed", year), np.round(hourly, 2), hourly)
        meets_minimum = (hours >= p.medical_improvement_hours) & (
            rate >= gov.dol.minimum_wage
        )
        work_test = where(improved, meets_minimum, working) | person(
            "ny_mbi_wpd_in_grace_period", period
        )
        limits = gov.hhs.medicaid.eligibility.categories.senior_or_disabled.assets.limit
        married = _ssi_spouse_index(person, year) >= 0
        resource_limit = where(married, limits.couple.NY, limits.individual.NY)
        income = person("ny_mbi_wpd_countable_income", period)
        resources = person("ny_mbi_wpd_countable_resources", period)
        return (
            candidate
            & work_test
            & person("is_medicaid_immigration_status_eligible", year)
            & (income <= person("ny_mbi_wpd_income_limit", period))
            & (resources <= resource_limit)
        )
