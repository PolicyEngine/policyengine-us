from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_earned_income import (
    sum_monthly_income,
)


class ms_ccpp_countable_military_retirement_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Mississippi CCPP countable military retirement income"
    defined_for = StateCode.MS
    reference = (
        # Rule 5.5, PDF pages 24-25
        "https://www.mdhs.ms.gov/wp-content/uploads/2023/09/deccd-child-policy-manual-2021-1.pdf#page=24",
        # Rule 5.4, PDF pages 28-29
        "https://www.sos.ms.gov/adminsearch/ACCode/00000340c.pdf#page=28",
    )

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve annual cents through monthly proration.
        self.dtype = np.dtype(np.float64)

    def formula(person, period, parameters):
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        parent = person("is_parent", period.this_year)
        income = sum_monthly_income(person, period, ["military_retirement_income"])
        return where(head_or_spouse | parent, income, 0)
