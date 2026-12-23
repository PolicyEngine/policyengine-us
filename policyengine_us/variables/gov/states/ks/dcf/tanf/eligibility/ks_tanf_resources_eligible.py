from policyengine_us.model_api import *


class ks_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kansas TANF resource eligibility"
    definition_period = MONTH
    reference = (
        # K.A.R. 30-4-107
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=32",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm5000.htm#5110",
    )
    defined_for = StateCode.KS

    def formula(spm_unit, period, parameters):
        # Use the KEESM 5110 resource limit for the calculation month.
        p = parameters(period).gov.states.ks.dcf.tanf.resource_limit
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        # Round the sum to cents to remove float32 representation error.
        return np.round(resources.astype(np.float64), 2) <= p.amount
