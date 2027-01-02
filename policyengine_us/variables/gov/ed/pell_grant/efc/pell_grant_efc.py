from policyengine_us.model_api import *


class pell_grant_efc(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant expected family contribution"
    definition_period = YEAR
    reference = (
        # PDF pages 7, 9-10
        "https://fsapartners.ed.gov/sites/default/files/2021-08/2223EFCFormulaGuide.pdf#page=7",
        # PDF pages 5-7, automatic zero EFC
        "https://fsapartners.ed.gov/sites/default/files/2022-08/2324EFCFormulaGuide.pdf#page=5",
    )

    def formula(person, period, parameters):
        formula = person("pell_grant_formula", period)
        head = person("pell_grant_head_contribution", period)
        student = person("pell_grant_dependent_contribution", period)
        head_income = person.tax_unit("pell_grant_primary_income", period)
        p = parameters(period).gov.ed.pell_grant.efc

        # Round the per-student share and any supplied contribution before
        # adding them. Formula A line 28 enters zero for a negative share.
        head = max_(0, np.floor(head + 0.5))
        student = where(
            formula == formula.possible_values.A, np.floor(student + 0.5), 0
        )
        # The automatic zero has the simplified formula's other conditions.
        automatic_zero = (
            person("pell_grant_simplified_formula_applies", period)
            & (formula != formula.possible_values.B)
            & (np.floor(head_income + 0.5) <= p.automatic_zero)
        )
        return where(automatic_zero, 0, max_(0, head + student))
