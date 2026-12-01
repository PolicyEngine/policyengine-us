from policyengine_us.model_api import *


class nj_wfnj_payment_levels(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ payment levels"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    # PDF pages 48 and 85-86.
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=48"

    def formula(spm_unit, period, parameters):
        size = add(
            spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]
        ).astype(int)
        p = parameters(period).gov.states.nj.njdhs.wfnj
        capped_size = min_(size, p.max_household_size)
        additional = size - capped_size
        base = p.payment_levels.amount[max_(capped_size, 1)]
        additional_amount = p.payment_levels.additional_person * additional
        return where(size > 0, base + additional_amount, 0)
