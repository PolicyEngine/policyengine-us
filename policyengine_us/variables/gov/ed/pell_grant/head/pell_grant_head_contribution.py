from policyengine_us.model_api import *


class pell_grant_head_contribution(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head contribution"
    definition_period = YEAR
    # PDF pages 7, 9
    reference = "https://fsapartners.ed.gov/sites/default/files/2021-08/2223EFCFormulaGuide.pdf#page=7"

    def formula(person, period, parameters):
        adjusted_available_income = person(
            "pell_grant_head_adjusted_available_income", period
        )
        formula = person("pell_grant_formula", period)
        p = parameters(period).gov.ed.pell_grant
        if not p.uses_sai:
            # The EFC worksheet applies the rates to a whole-dollar amount.
            adjusted_available_income = np.floor(adjusted_available_income + 0.5)
        positive_head_contribution = p.head.marginal_rate.calc(
            adjusted_available_income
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
            return total
        else:
            # EFC line 26 rounds the total before dividing by the number
            # in college. The EFC formula rounds each student's share.
            # Whole dollars times whole percents give whole cents. Restore
            # them so that a floating-point 0.49999 still rounds up.
            total = np.floor(np.round(total, 2) + 0.5)
            dependents = person.tax_unit("pell_grant_dependents_in_college", period)
            # The student being assessed is in college, so the number is at
            # least one even when no dependent counts, as in Formula B.
            return total / max_(dependents, 1)
