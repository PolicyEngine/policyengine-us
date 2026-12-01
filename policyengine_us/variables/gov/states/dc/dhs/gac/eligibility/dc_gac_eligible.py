from policyengine_us.model_api import *


class dc_gac_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC General Assistance for Children (GAC)"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(c)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)",
    )
    defined_for = "dc_gac_income_eligible"

    def formula(spm_unit, period, parameters):
        has_eligible_child = add(spm_unit, period, ["dc_gac_eligible_child"]) > 0
        resources_eligible = spm_unit("dc_tanf_resources_eligible", period)

        return has_eligible_child & resources_eligible

    def formula_1999_04_20(spm_unit, period, parameters):
        eligible_child = spm_unit.members("dc_gac_eligible_child", period)
        p = parameters(period).gov.states.dc.dhs.tanf.resource_limit
        # Before October 2002, only members aged 60 or older raised the limit.
        return eligible_with_resources(spm_unit, period, eligible_child, p.lower.amount)

    def formula_2002_10_01(spm_unit, period, parameters):
        person = spm_unit.members
        eligible_child = person("dc_gac_eligible_child", period)
        disabled = person("is_usda_disabled", period.this_year)
        p = parameters(period).gov.states.dc.dhs.tanf.resource_limit
        limit = where(
            spm_unit.any(eligible_child & disabled), p.higher.amount, p.lower.amount
        )
        return eligible_with_resources(spm_unit, period, eligible_child, limit)


def eligible_with_resources(spm_unit, period, eligible_child, limit):
    person = spm_unit.members
    year = period.this_year
    countable_resources = (
        max_(person("bank_account_assets", year), 0)
        + max_(person("stock_assets", year), 0)
        + max_(person("bond_assets", year), 0)
        + max_(person("dc_gac_other_countable_resources", year), 0)
    )
    # Compare whole cents so float32 balances at the limit qualify.
    resources = np.round(spm_unit.sum(where(eligible_child, countable_resources, 0)), 2)
    has_minor_head = spm_unit.any(
        eligible_child
        & person("dc_gac_is_minor", period)
        & person("dc_gac_is_assistance_unit_head", period)
    )
    return spm_unit.any(eligible_child) & (resources <= limit) & ~has_minor_head
