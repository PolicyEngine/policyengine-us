from policyengine_us.model_api import *


class tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Temporary Assistance for Needy Families (TANF) gross earned income"
    unit = USD
    definition_period = MONTH

    adds = "gov.hhs.tanf.cash.income.sources.earned"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve exact annual cents through monthly division on high-dollar inputs.
        self.dtype = np.dtype(np.float64)
