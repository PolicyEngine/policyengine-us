from policyengine_us.model_api import *


class ma_eaedc_eligible_elderly_present(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible elderly present for the Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=58",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/EAEDC.htm",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("ma_eaedc_elderly_applicant", period))
