from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.ccap.ri_ccap_countable_income import (
    family_amounts,
    qualifying_worker,
)


class ri_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Rhode Island CCAP family co-payment"
    definition_period = MONTH
    defined_for = StateCode.RI
    reference = (
        "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.6.1",
        "https://dhs.ri.gov/media/10606/download?language=en",
    )

    def formula(spm_unit, period, parameters):
        is_homeless = spm_unit.household("is_homeless", period.this_year)
        p = parameters(period).gov.states.ri.dhs.ccap
        income, guideline = family_amounts(spm_unit, period, parameters)
        fpl_ratio = where(guideline > 0, income / guideline, 0)
        copay = income * p.copay.rate.calc(fpl_ratio) / (100 * MONTHS_IN_YEAR)
        exempt = is_homeless | qualifying_worker(spm_unit, period, p)
        return where(exempt, 0, copay)
