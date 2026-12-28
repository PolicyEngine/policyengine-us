from policyengine_us.model_api import *


class ne_adc_grant_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Number of people in the Nebraska ADC grant unit"
    definition_period = MONTH
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=4"
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        return spm_unit("ne_adc_unit_size", period)

    def formula_2015_07_01(spm_unit, period, parameters):
        immigration_eligible = spm_unit.members(
            "ne_adc_immigration_status_eligible", period.this_year
        )
        # Only subtract people still included in the assistance unit.
        members = spm_unit.members("ne_adc_unit_member", period)
        excluded_members = spm_unit.sum(members & ~immigration_eligible)
        return max_(spm_unit("ne_adc_unit_size", period) - excluded_members, 0)
