from policyengine_us.model_api import *


class in_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Indiana Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-14-2-5",
        # IC 12-14-2-5.1(c)
        "https://iga.in.gov/ic/2026/Title_12.html",
        "https://iar.iga.in.gov/code/2026/470/10.3#470-10.3-4-4",
        # PDF pages 41-42
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=41",
        "https://www.in.gov/fssa/dfr/files/TANF-State-Plan-Renewal-eff-Jan-1-2023.pdf#page=27",
    )
    defined_for = "in_tanf_eligible"

    def formula(spm_unit, period, parameters):
        maximum_benefit = spm_unit("in_tanf_maximum_benefit", period)
        countable_income = spm_unit("in_tanf_countable_income_for_payment", period)
        benefit = max_(maximum_benefit - countable_income, 0)
        # Cap at the maximum benefit so negative countable income cannot
        # inflate the grant above the maximum.
        return min_(benefit, maximum_benefit)

    def formula_2011_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states["in"].fssa.tanf.amount_of_assistance
        maximum_benefit = spm_unit("in_tanf_maximum_benefit", period)
        countable_income = spm_unit("in_tanf_countable_income_for_payment", period)
        # Cap at the maximum benefit so negative countable income cannot
        # inflate the grant above the maximum.
        regular = np.clip(maximum_benefit - countable_income, 0, maximum_benefit)
        gets_minimum = spm_unit("in_tanf_minimum_grant_eligible", period)
        return where(gets_minimum, p.minimum_grant, regular)
