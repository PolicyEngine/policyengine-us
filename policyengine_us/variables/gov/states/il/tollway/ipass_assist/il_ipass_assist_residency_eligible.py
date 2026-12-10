from policyengine_us.model_api import *


class il_ipass_assist_residency_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Meets I-PASS Assist residency or Illinois income tax requirement"
    reference = "https://agency.illinoistollway.com/assist"

    def formula(spm_unit, period, parameters):
        # Tollway qualifications include Illinois residents and nonresidents
        # who pay Illinois state income tax. For nonresidents, Illinois tax
        # paid must be supplied as an input because the state tax model
        # computes resident taxes only.
        il_resident = spm_unit.household("state_code", period) == StateCode.IL
        # Illinois residents qualify without having to compute their taxes.
        if il_resident.all():
            return il_resident
        pays_il_tax = spm_unit.members.tax_unit("il_income_tax", period) > 0
        return il_resident | spm_unit.any(pays_il_tax)
