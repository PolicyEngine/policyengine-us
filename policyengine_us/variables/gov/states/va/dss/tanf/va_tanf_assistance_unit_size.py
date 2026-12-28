from policyengine_us.model_api import *


class va_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Size of the Virginia TANF assistance unit"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Preserve any reported SPM unit size, less SSI recipients and people "
        "who fail the applicable immigration test. Excluded adults without "
        "eligible status may still contribute deemed income."
    )
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=8"

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_size", period.this_year)

    def formula_2010_11(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        member = spm_unit.members("va_tanf_is_assistance_unit_member", period)
        return max_(size - spm_unit.sum(~member), 0)
