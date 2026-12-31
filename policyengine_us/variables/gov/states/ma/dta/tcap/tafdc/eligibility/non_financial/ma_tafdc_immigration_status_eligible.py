from policyengine_us.model_api import *


class ma_tafdc_immigration_status_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) due to immigration status"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-430"
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        status = spm_unit.members("immigration_status", period)
        statuses = status.possible_values
        excluded = (
            (status == statuses.UNDOCUMENTED)
            | (status == statuses.NONIMMIGRANT)
            | (status == statuses.ASYLUM_APPLICANT)
        )
        return spm_unit.any(~excluded)
