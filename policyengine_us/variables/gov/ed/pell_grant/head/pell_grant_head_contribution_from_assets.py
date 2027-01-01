from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import worksheet_step


class pell_grant_contribution_from_assets(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head contribution from assets"
    definition_period = YEAR
    # PDF pages 7, 9
    reference = "https://fsapartners.ed.gov/sites/default/files/2021-08/2223EFCFormulaGuide.pdf#page=7"

    def formula(person, period, parameters):
        assets = person.tax_unit("pell_grant_head_assets", period)
        simplified = person("pell_grant_simplified_formula_applies", period)
        formula = person("pell_grant_formula", period)
        p = parameters(period).gov.ed.pell_grant
        if not p.uses_sai:
            # The EFC worksheet applies the rate to whole-dollar assets.
            assets = np.floor(assets + 0.5)
        contribution = assets * p.head.asset_assessment_rate[formula] * ~simplified
        if p.uses_sai:
            return worksheet_step(person, period, contribution)
        # EFC line 24 enters a nonnegative whole-dollar contribution
        # before adding it to available income.
        return max_(0, np.floor(contribution + 0.5))
