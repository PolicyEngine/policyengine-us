from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.liheap.ne_liheap_gross_income import (
    countable_gross_income,
)


class ne_liheap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Nebraska LIHEAP income eligibility"
    defined_for = StateCode.NE
    reference = (
        # Pages 1-2: income limits and the heating payment table.
        "https://dhhs.ne.gov/Documents/Low%20Income%20Home%20Energy%20Assistance%20Program%20%28LIHEAP%29%20Guidance%20Document%202026.pdf#page=1",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/476%20NAC%202%20(06-26-2022).pdf/1747#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.liheap
        income = countable_gross_income(spm_unit, period, parameters)
        fpg = spm_unit("ne_liheap_fpg", period)
        # Drop the noise of double precision, far below any fraction of a cent
        # that proration can leave.
        return (fpg > 0) & (np.round(income, 6) <= fpg * p.income_limit)
