from policyengine_us.model_api import *


class de_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF"
    unit = USD
    definition_period = MONTH
    # PDF pages 10, 15, 17 of the second source
    reference = (
        "https://www.law.cornell.edu/regulations/delaware/16-Del-Admin-Code-SS-4000-4008",
        "https://regulations.delaware.gov/api/AdminCode/title16/4000/e3ad16a9-edc5-4935-a97b-fb9e2ca33b12#page=10",
    )
    defined_for = "de_tanf_eligible"

    def formula(spm_unit, period, parameters):
        # Per DSSM 4008 / State Plan Exhibit 1 Step 3 (Benefit Calculation):
        # Net income = countable earned ($90 + $30 + 1/3 + childcare) + unearned
        p = parameters(period).gov.states.de.dhss.tanf

        countable_income = spm_unit("de_tanf_countable_income", period)

        # Deficit = Standard of Need - Net Income
        standard_of_need = spm_unit("de_tanf_standard_of_need", period)
        # Round, because amounts are stored in single precision.
        deficit = max_(np.round(standard_of_need - countable_income, 3), 0)

        # Remainder = Deficit * 50%
        remainder = deficit * p.benefit.deficit_rate

        # Grant = min(Remainder, Payment Standard)
        payment_standard = spm_unit("de_tanf_payment_standard", period)

        grant = min_(remainder, payment_standard)

        # DSSM 4010, example 3, subtracts her budgetable income directly
        # from the one-person payment amount after both parents qualify.
        couple = spm_unit("de_tanf_due_month_couple", period)
        if np.any(couple):
            mother = spm_unit("de_tanf_mother_income", period)
            grant = where(couple, np.round(payment_standard - mother, 3), grant)

        # Per DSSM 4007, no grant below $10 is issued. The worked examples in
        # DSSM 4008.1.3 and 4008.2 drop the cents.
        return where(grant >= p.benefit.minimum_grant, np.floor(grant), 0)
