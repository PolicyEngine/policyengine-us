from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ccap.eligibility.ak_ccap_family_member import (
    ccap_smi,
)


class ak_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Alaska CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=907",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=173",
    )

    def formula(spm_unit, period, parameters):
        countable = spm_unit("ak_ccap_countable_income", period)
        # Manual §4070-4 A.1 counts parents and minor children, excluding
        # co-resident relatives when the parent links identify the family.
        smi = ccap_smi(spm_unit, period, parameters)
        smi_rate = parameters(period).gov.states.ak.dpa.ccap.income.smi_rate
        return countable <= smi * smi_rate
