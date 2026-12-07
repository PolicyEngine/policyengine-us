from policyengine_us.model_api import *


class dc_medicaid_ltss_spenddown_budget_start_offset(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    default_value = -1
    label = "DC Medicaid LTSS 6-month spenddown budget start offset"
    documentation = (
        "Optional explicit month offset (0-5) from the start of the DC 6-month "
        "LTCSS medically needy spenddown budget period (SPA DC-22-0014 p. 18; "
        "29 DCMR § 9516). Negative sentinel (-1) walks back up to 5 prior "
        "months with continuous explicit INSTITUTIONAL setting."
    )
    reference = (
        "https://www.medicaid.gov/sites/default/files/2023-04/DC-22-0014.pdf#page=18",
    )

    def formula(person, period, parameters):
        return np.full(person.count, -1, dtype=np.int64)
