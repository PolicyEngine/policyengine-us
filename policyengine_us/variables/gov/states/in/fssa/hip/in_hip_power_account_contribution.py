from importlib import import_module

from policyengine_us.model_api import *

contribution_by_income = import_module(
    "policyengine_us.variables.gov.states.in.fssa.hip._contribution_by_income"
).contribution_by_income


class in_hip_power_account_contribution(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana HIP POWER Account annual contribution"
    unit = USD
    documentation = (
        "Annual Indiana Healthy Indiana Plan (HIP) POWER Account contribution "
        "paid by the tax unit. Monthly per-adult tier keyed on the tax unit's "
        "income as a fraction of the federal poverty line, multiplied by the "
        "count of enrolled expansion adults and the number of months with "
        "active collection. Collection was suspended in March 2020, for the "
        "COVID-19 public health emergency and after the 2024 court ruling. "
        "From February 2015 through December 2017 the "
        "contribution is instead 2 percent of household income, at least $1 a "
        "month for each paying member. Pregnant women, American Indians and "
        "Alaska Natives, and SSI recipients pay nothing. Members in HIP Basic "
        "paid nothing either, but no entry identifies them."
    )
    definition_period = YEAR
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/hip/about-hip/power-accounts/"

    def formula(tax_unit, period, parameters):
        by_income = contribution_by_income(tax_unit, period, parameters)
        if by_income is not None:
            return by_income
        p = parameters(period).gov.states["in"].fssa.hip.power_account
        months = sum(
            parameters(month).gov.states["in"].fssa.hip.power_account.active
            for month in period.get_subperiods(MONTH)
        )
        if not months:
            return 0
        n_hip_adults = tax_unit.sum(tax_unit.members("is_hip_eligible_adult", period))
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        monthly_per_adult = p.contribution_amount.calc(income_level)
        return monthly_per_adult * n_hip_adults * months
