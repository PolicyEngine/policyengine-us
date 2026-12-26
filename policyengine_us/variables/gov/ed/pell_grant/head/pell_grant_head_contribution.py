from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    uses_earlier_year,
    worksheet_step,
)


class pell_grant_head_contribution(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head contribution"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087oo/#e",
        "https://uscode.house.gov/us/usc/t20/s1087qq/#d",
        "https://fsapartners.ed.gov/sites/default/files/2024-01/20242025FAFSAPellEligibilityandSAIGuide.pdf#page=18",
    )

    def formula(person, period, parameters):
        adjusted_available_income = person(
            "pell_grant_head_adjusted_available_income", period
        )
        formula = person("pell_grant_formula", period)
        p = parameters(period).gov.ed.pell_grant
        positive_head_contribution = p.head.marginal_rate.calc(
            adjusted_available_income
        )
        if p.uses_sai:
            # The award year's own table. Without the second preceding tax
            # year, the earlier table stays.
            positive_head_contribution = where(
                uses_earlier_year(person, period),
                p.sai.contribution_rate.calc(adjusted_available_income),
                positive_head_contribution,
            )
        negative_head_contribution = max_(
            adjusted_available_income * p.head.negative_rate,
            p.head.min_contribution,
        )
        total_head_contribution = where(
            adjusted_available_income >= 0,
            positive_head_contribution,
            negative_head_contribution,
        )
        total = where(
            formula == formula.possible_values.B,
            adjusted_available_income,
            total_head_contribution,
        )

        if p.uses_sai:
            return worksheet_step(person, period, total)
        else:
            # EFC divides by number of dependents in college
            dependents = person.tax_unit("pell_grant_dependents_in_college", period)
            amount_per_dependent = np.zeros_like(total)
            mask = dependents > 0
            amount_per_dependent[mask] = total[mask] / dependents[mask]
            return amount_per_dependent
