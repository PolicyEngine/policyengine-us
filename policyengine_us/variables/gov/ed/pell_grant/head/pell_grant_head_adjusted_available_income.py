from policyengine_us.model_api import *


class pell_grant_head_adjusted_available_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head adjusted available income"
    documentation = (
        "Available income plus the contribution from assets of a dependent "
        "student's parents, or of an independent student and spouse (Formula "
        "A line 18 of the Student Aid Index formula). May be negative."
    )
    definition_period = YEAR
    reference = (
        # PDF pages 7, 9
        "https://fsapartners.ed.gov/sites/default/files/2021-08/2223EFCFormulaGuide.pdf#page=7",
        "https://uscode.house.gov/us/usc/t20/s1087oo/#b-1",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=12",
    )

    def formula(person, period, parameters):
        available_income = person("pell_grant_head_available_income", period)
        from_assets = person("pell_grant_contribution_from_assets", period)
        if not parameters(period).gov.ed.pell_grant.uses_sai:
            # The EFC worksheet adds whole-dollar lines.
            available_income = np.floor(available_income + 0.5)
            from_assets = np.floor(from_assets + 0.5)
        return available_income + from_assets
