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
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        person = spm_unit.members
        elderly = person("monthly_age", period) >= p.elderly
        application_pending_or_denied = person(
            "ma_eaedc_ssi_application_pending_or_denied", period
        )
        receives_ssi = person("receives_ssi", period)
        return spm_unit.any(elderly & application_pending_or_denied & ~receives_ssi)
