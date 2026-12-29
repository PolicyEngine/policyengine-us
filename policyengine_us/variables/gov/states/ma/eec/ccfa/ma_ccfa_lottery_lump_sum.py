from policyengine_us.model_api import *


class ma_ccfa_lottery_lump_sum(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts CCFA gross lump-sum lottery payments received"
    unit = USD
    definition_period = DAY
    documentation = (
        "Total gross lottery lump sums received on this date. Report each "
        "payment on its date of receipt, including payments from a prior "
        "calendar year. Report recurring lottery installments separately."
    )
    reference = (
        "https://www.mass.gov/doc/eec-2021-procedures-manual-9-2021/download#page=43"
    )

    def formula(person, period, parameters):
        return 0
