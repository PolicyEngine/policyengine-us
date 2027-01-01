from policyengine_us.model_api import *


class sc_ccap_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.SC
    label = "South Carolina CCAP family size"
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=38",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=40",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_size", period.this_year)

    def formula_2025_01_01(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        outside = spm_unit.members("sc_ccap_is_outside_family", period.this_year)
        return max_(1, size - spm_unit.sum(outside))
