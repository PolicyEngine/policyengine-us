from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    supplement_medicaid_enrolled,
)


class in_ssp_rcap_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Indiana Residential Care Assistance Program"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/in.html",
        "https://www.in.gov/fssa/ddars/files/RCAP-Provider-Guide.pdf#page=10",
    )

    def formula(person, period, parameters):
        # SSA 2011: "adult Medicaid or SSI recipients who, because of
        # age, blindness, or disability, are unable to reside in their
        # own home and need care in a residential facility."
        # Indiana RCAP page: "at least 65 years of age, or blind or disabled."
        is_abd = person("is_ssi_aged_blind_disabled", period.this_year)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        age = person("age", period.this_year)
        p = parameters(period).gov.states["in"].fssa.ssp
        age_eligible = age >= p.age_threshold
        living_arrangement = person("in_ssp_living_arrangement", period)
        arrangements = living_arrangement.possible_values
        in_residential = (living_arrangement == arrangements.LICENSED_RESIDENTIAL) | (
            living_arrangement == arrangements.UNLICENSED_RESIDENTIAL
        )
        candidate = is_abd & age_eligible & in_residential
        return (candidate & receives_ssi) | supplement_medicaid_enrolled(
            person, period, candidate & ~receives_ssi, "IN"
        )

    def formula_2017_09_07(person, period, parameters):
        otherwise_eligible = in_ssp_rcap_eligible.formula(person, period, parameters)
        p = parameters(period)
        rcap = p.gov.states["in"].fssa.ssp.rcap
        year = period.this_year

        arrangement = person("in_ssp_living_arrangement", period)
        is_licensed = arrangement == arrangement.possible_values.LICENSED_RESIDENTIAL
        income_limit = where(
            is_licensed,
            rcap.gross_income_limit.licensed,
            rcap.gross_income_limit.county_home,
        )
        # Use income before SSI disregards and include the month's federal SSI.
        gross_earnings = add(person, year, p.gov.ssa.ssi.income.sources.earned)
        unearned_income = person("ssi_unearned_income", year)
        gross_monthly_income = (
            max_(gross_earnings, 0).astype(float) + max_(unearned_income, 0)
        ) / MONTHS_IN_YEAR + person("ssi", period)
        income_eligible = np.round(gross_monthly_income, 2) <= income_limit

        spouse = _ssi_spouse_index(person, year)
        lives_with_spouse = spouse >= 0
        own_resources = person("ssi_countable_resources", year).astype(float)
        resources = own_resources + where(
            lives_with_spouse, own_resources[max_(spouse, 0)], 0
        )
        resource_limit = where(
            lives_with_spouse,
            rcap.resource_limit.with_spouse,
            rcap.resource_limit.individual,
        )
        resource_eligible = np.round(resources, 2) < resource_limit

        return otherwise_eligible & income_eligible & resource_eligible
