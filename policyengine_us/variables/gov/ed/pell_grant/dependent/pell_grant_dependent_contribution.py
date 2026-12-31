from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import worksheet_step


class pell_grant_dependent_contribution(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant dependent contribution"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087oo#g_1",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=14",
    )

    def formula(person, period, parameters):
        assets = person("pell_grant_countable_assets", period)
        simplified = person("pell_grant_simplified_formula_applies", period)
        income = person("pell_grant_dependent_available_income", period)
        allowances = person("pell_grant_dependent_allowances", period)
        p = parameters(period).gov.ed.pell_grant.dependent
        # The floor applies to the contribution from income only
        # (20 U.S.C. 1087oo(g)(1), Formula A line 30).
        income_contribution = max_(
            worksheet_step(
                person, period, (income - allowances) * p.income_assessment_rate
            ),
            p.min_income_contribution,
        )
        adjusted_assets = worksheet_step(
            person, period, assets * p.asset_assessment_rate * ~simplified
        )
        return income_contribution + adjusted_assets
