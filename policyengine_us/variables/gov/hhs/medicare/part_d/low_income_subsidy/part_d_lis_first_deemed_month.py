from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    first_deemed_month,
)


class part_d_lis_first_deemed_month(Variable):
    value_type = int
    entity = Person
    label = "First month of deemed eligibility for Medicare Extra Help this year"
    definition_period = YEAR
    documentation = (
        "Month from 1 through 12, or zero when current-year deeming is unknown. "
        "Uses reported SSI receipt, positive SSI payments or reported MSP "
        "participation. Annual full-benefit Medicaid enrollment and undated "
        "annual reports stand in for January when the start is unknown. "
        "Section 1619(b) status counts only through full-benefit Medicaid "
        "enrollment, because 42 U.S.C. 1382h(b)(1) treats it as SSI receipt "
        "only for Title XIX."
    )
    reference = (
        "https://www.ecfr.gov/current/title-20/section-418.3105",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
        "https://www.ssa.gov/OP_Home/ssact/title16b/1619.htm",
    )

    def formula_2006(person, period, parameters):
        return first_deemed_month(person, period, dated_only=False)
