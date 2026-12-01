from policyengine_us.model_api import *


class me_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=10",
    )
    defined_for = "me_tanf_eligible"

    def formula(spm_unit, period, parameters):
        standard_of_need = spm_unit("me_tanf_standard_of_need", period)
        countable_income = spm_unit("me_tanf_countable_income", period)
        maximum_benefit = spm_unit("me_tanf_maximum_benefit", period)
        return min_(max_(standard_of_need - countable_income, 0), maximum_benefit)

    def formula_2024_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        basic_grant = me_tanf.formula(spm_unit, period, parameters)
        countable_income = spm_unit("me_tanf_countable_income", period)
        child_support = add(spm_unit, period, ["child_support_received"])
        child_support_above_pass_through = max_(
            child_support - p.child_support_deduction, 0
        )
        housing_test_income = (
            basic_grant + countable_income + child_support_above_pass_through
        )

        shelter_costs = _monthly_shelter_costs(spm_unit, period)
        qualifies_for_allowance = (shelter_costs > 0) & (
            shelter_costs >= housing_test_income * p.special_need_housing.income_share
        )
        # Chapter IV G(4)-(6): Increase both grant limits by the allowance,
        # then round down the final payment.
        allowance = where(qualifies_for_allowance, p.special_need_housing.amount, 0)
        return np.floor(basic_grant + allowance)


def _monthly_shelter_costs(spm_unit, period):
    year = period.this_year
    simulation = spm_unit.simulation
    # Reported tenant rent gives the share owed by the family. Calculated
    # rent depends on HUD assistance, which counts TANF as income.
    if has_input_for_period(simulation, "rent", year):
        tenant_rent = add(spm_unit, period, ["rent"])
    else:
        gross_rent = add(spm_unit, period, ["pre_subsidy_rent"])
        if has_input_for_period(simulation, "housing_assistance", year):
            reported_subsidy = spm_unit("housing_assistance", period)
            tenant_rent = max_(gross_rent - reported_subsidy, 0)
        else:
            subsidized = spm_unit(
                "receives_housing_assistance", year
            ) | spm_unit.household("is_in_public_housing", year)
            tenant_rent = where(subsidized, 0, gross_rent)
    ownership_costs = add(
        spm_unit,
        period,
        ["mortgage_payments", "real_estate_taxes", "homeowners_insurance"],
    )
    return tenant_rent + ownership_costs
