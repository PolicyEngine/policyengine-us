from policyengine_us.model_api import *


class dc_gac_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC General Assistance for Children (GAC)"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(c)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-201.01#(5A)",
        "https://dhs.dc.gov/sites/default/files/2026-09/DC%20TANF%20State%20Plan_October%202026_Final.pdf#page=40",
    )
    defined_for = "dc_gac_income_eligible"

    def formula(spm_unit, period, parameters):
        has_eligible_child = add(spm_unit, period, ["dc_gac_eligible_child"]) > 0
        resources_eligible = spm_unit("dc_tanf_resources_eligible", period)

        return has_eligible_child & resources_eligible

    def formula_1999_04_20(spm_unit, period, parameters):
        p = parameters(period).gov.states.dc.dhs.tanf
        person = spm_unit.members
        year = period.this_year
        eligible_child = person("dc_gac_eligible_child", period)
        age = person("monthly_age", period)

        cash_assets = (
            person("bank_account_assets", year)
            + person("stock_assets", year)
            + person("bond_assets", year)
        )
        # Compare whole cents so float32 balances at the limit qualify.
        resources = np.round(spm_unit.sum(where(eligible_child, cash_assets, 0)), 2)
        elderly_or_disabled = (age >= p.resource_limit.higher.age_threshold) | person(
            "is_disabled", year
        )
        resource_limit = where(
            spm_unit.any(eligible_child & elderly_or_disabled),
            p.resource_limit.higher.amount,
            p.resource_limit.lower.amount,
        )

        full_time_secondary_student = person("is_full_time_student", year) & person(
            "is_in_secondary_school", year
        )
        minor_age_limit = where(
            full_time_secondary_student,
            p.age_threshold.student_dependent,
            p.age_threshold.minor_child,
        )
        has_minor_head = spm_unit.any(
            person("is_household_head", period) & (age < minor_age_limit)
        )
        return (
            spm_unit.any(eligible_child)
            & (resources <= resource_limit)
            & ~has_minor_head
        )
