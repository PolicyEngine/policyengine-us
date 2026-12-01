from policyengine_us.model_api import *


class ky_ktap_benefit_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Number of eligible people in the Kentucky K-TAP benefit group"
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=12"
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(spm_unit.members("ky_ktap_benefit_group_member", period))
