from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import worksheet_step


class pell_grant_dependent_contribution(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant dependent contribution"
    definition_period = YEAR
    reference = (
        # PDF pages 7, 10
        "https://fsapartners.ed.gov/sites/default/files/2021-08/2223EFCFormulaGuide.pdf#page=7",
        "https://www.law.cornell.edu/uscode/text/20/1087oo#g_1",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=14",
    )

    def formula(person, period, parameters):
        assets = person("pell_grant_countable_assets", period)
        simplified = person("pell_grant_simplified_formula_applies", period)
        income = person("pell_grant_dependent_available_income", period)
        allowances = person("pell_grant_dependent_allowances", period)
        p = parameters(period).gov.ed.pell_grant
        if not p.uses_sai:
            # Each worksheet line is a whole dollar before a rate applies.
            income = np.floor(income + 0.5)
            allowances = np.floor(allowances + 0.5)
            # Formula A lines 46 and 47 exclude negative assets.
            assets = max_(0, np.floor(assets + 0.5))
        income_contribution = (income - allowances) * p.dependent.income_assessment_rate
        asset_contribution = assets * p.dependent.asset_assessment_rate * ~simplified
        if p.uses_sai:
            return max_(
                worksheet_step(person, period, income_contribution),
                p.dependent.min_income_contribution,
            ) + worksheet_step(person, period, asset_contribution)
        income_contribution = max_(
            income_contribution, p.dependent.min_income_contribution
        )
        # EFC line 51 adds the whole-dollar results of lines 44 and 50.
        income_contribution = np.floor(income_contribution + 0.5)
        asset_contribution = np.floor(asset_contribution + 0.5)
        return income_contribution + asset_contribution
