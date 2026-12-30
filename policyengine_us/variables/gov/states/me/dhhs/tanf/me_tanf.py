from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    annual_child_support,
)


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
        return _basic_grant(spm_unit, period)

    def formula_2019_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        basic_grant = _basic_grant(spm_unit, period)
        countable_income = spm_unit("me_tanf_countable_income", period)
        child_support = annual_child_support(spm_unit, period)
        child_support_cents = max_(
            np.rint(child_support * 100) - 1_200 * p.child_support_deduction, 0
        )

        # Compare annual cents to preserve a cent-exact monthly threshold.
        grant_cents = np.rint(basic_grant.astype(float) * 100)
        income_cents = np.rint(countable_income.astype(float) * 100)
        housing_test_income = 12 * (grant_cents + income_cents) + child_support_cents
        shelter_costs = _annual_shelter_cost_cents(spm_unit, period)
        housing_only_requirements_met = spm_unit(
            "me_tanf_child_support_assignment_met", period
        ) & spm_unit("me_tanf_aspire_requirement_met", period)
        qualifies_for_allowance = (
            spm_unit.any(spm_unit.members("me_tanf_is_assistance_unit_member", period))
            & (shelter_costs > 0)
            & (
                shelter_costs
                >= housing_test_income * p.special_need_housing.income_share
            )
            & ((basic_grant >= 1) | housing_only_requirements_met)
        )
        # Chapter IV G(4)-(6): Increase both grant limits by the allowance,
        # then round down the final payment.
        grant = basic_grant + where(
            qualifies_for_allowance, p.special_need_housing.amount, 0
        )
        # Float32 noise below a tenth of a cent must not cost a dollar.
        dollars = np.floor(np.round(grant.astype(float), 3))
        return where(period.start.date >= date(2024, 10, 1), dollars, grant)


def _basic_grant(spm_unit, period):
    standard_of_need = spm_unit("me_tanf_standard_of_need", period)
    countable_income = spm_unit("me_tanf_countable_income", period)
    maximum_benefit = spm_unit("me_tanf_maximum_benefit", period)
    return min_(max_(standard_of_need - countable_income, 0), maximum_benefit)


def _annual_shelter_cost_cents(spm_unit, period):
    year = period.this_year
    simulation = spm_unit.simulation
    # Read supplied amounts only: calculated rent and subsidy depend on TANF.
    reported_rent = spm_unit("me_tanf_reported_tenant_rent", year)
    if has_input_for_period(simulation, "rent", year):
        rent = spm_unit.sum(spm_unit.members("rent", year))
        reported_rent = where((reported_rent < 0) & (rent > 0), rent, reported_rent)

    reported_subsidy = spm_unit("me_tanf_reported_housing_subsidy", year)
    if has_input_for_period(simulation, "housing_assistance", year):
        subsidy = spm_unit("housing_assistance", year)
        reported_subsidy = where(
            (reported_subsidy < 0) & (subsidy > 0), subsidy, reported_subsidy
        )

    subsidized = spm_unit("receives_housing_assistance", year) | spm_unit.household(
        "is_in_public_housing", year
    )
    gross_rent_cents = np.rint(
        spm_unit.sum(spm_unit.members("pre_subsidy_rent", year)) * 100
    )
    subsidy_cents = np.rint(reported_subsidy.astype(float) * 100)
    tenant_rent_cents = where(
        reported_rent >= 0,
        np.rint(reported_rent.astype(float) * 100),
        where(
            reported_subsidy >= 0,
            max_(gross_rent_cents - subsidy_cents, 0),
            where(subsidized, 0, gross_rent_cents),
        ),
    )
    ownership_costs = (
        spm_unit("mortgage_payments", year).astype(float)
        + spm_unit.sum(spm_unit.members("real_estate_taxes", year))
        + spm_unit("homeowners_insurance", year)
    )
    countable_share = spm_unit("me_tanf_shelter_cost_share", period)
    return (tenant_rent_cents + np.rint(ownership_costs * 100)) * countable_share
