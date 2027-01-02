from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.liheap.payment.ga_liheap_lower_income import (
    level_one,
    senior_amount,
)


class ga_liheap_cooling(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Georgia LIHEAP regular cooling benefit"
    defined_for = "ga_liheap_cooling_eligible"
    reference = (
        "https://liheapch.acf.gov/docs/2027/benefits-matrices/GA_BenefitMatrix_2027.xlsx",
        "https://liheapch.acf.gov/docs/2026/benefits-matricies/GA_BenefitMatrix_Heat-Cool_2026.pdf",
        "https://liheapch.acf.gov/docs/2025/benefits-matricies/GA_BenefitMatrix_2025.pdf",
        "https://liheapch.acf.gov/docs/2023/benefits-matricies/GA_BenefitMatrix_2023.pdf",
        # FY2026 state plan section 3.6 ($400 to $500) and item 16.1 (no senior
        # maximum).
        # PDF pages 11, 30
        "https://liheapch.acf.gov/docs/2026/state-plans/GA_Plan_2026.pdf#page=11",
        # PAMMS chapter 100: one cooling benefit per program year.
        "https://pamms.dhs.ga.gov/dfcs/_exports/liheap.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.liheap.cooling.amount
        # Step 1 sets the income level as for heating. Step 2 prints one cooling
        # amount per level for every main heating fuel, with no cap at the bill.
        lower_income = level_one(spm_unit, period, parameters)
        amount = where(lower_income, p.lower_income, p.higher_income)
        # The senior maximum only applies when a cooling benefit exists.
        senior = senior_amount(spm_unit, period, parameters)
        return where(amount > 0, max_(amount, senior), 0)
