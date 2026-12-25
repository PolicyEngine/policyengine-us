from policyengine_us.model_api import *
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
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-10-6-2.1",
        "https://www.in.gov/fssa/resource-guide/#Residential_Care_Assistance_Program",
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
