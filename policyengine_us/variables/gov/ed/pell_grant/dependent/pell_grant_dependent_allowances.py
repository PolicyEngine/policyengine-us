from policyengine_us.model_api import *


class pell_grant_dependent_allowances(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant dependent allowances"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087oo/#g-4",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=14",
    )

    def formula(person, period, parameters):
        other_allowances = person("pell_grant_dependent_other_allowances", period)
        p = parameters(period).gov.ed.pell_grant
        ipa = p.dependent.ipa
        # Allowance for the parents' negative adjusted available income
        # (20 U.S.C. 1087oo(g)(4), Formula A line 26).
        head_adjusted_available_income = person(
            "pell_grant_head_adjusted_available_income", period
        )
        if not p.uses_sai:
            # The EFC worksheet adds whole-dollar lines.
            other_allowances = np.floor(other_allowances + 0.5)
            head_adjusted_available_income = np.floor(
                head_adjusted_available_income + 0.5
            )
        allowances_from_head = max_(-head_adjusted_available_income, 0)
        return ipa + allowances_from_head + other_allowances
