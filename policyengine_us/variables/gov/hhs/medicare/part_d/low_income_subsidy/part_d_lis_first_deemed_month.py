from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    first_automatic_month,
    msp_eligible_in_month,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


class part_d_lis_first_deemed_month(Variable):
    value_type = int
    entity = Person
    label = "First month of deemed eligibility for Medicare Extra Help this year"
    definition_period = YEAR
    documentation = (
        "Month from 1 through 12, or zero when current-year deeming is unknown. "
        "Supply part_d_lis_reported_first_deemed_month for a known determination. "
        "Uses reported SSI receipt, positive SSI payments or reported MSP "
        "participation. An earlier reported MSP eligibility month counts even "
        "when a later payment is the first on record. Modeled MSP eligibility "
        "serves as a proxy only without a known award. "
        "Annual full-benefit Medicaid enrollment and undated "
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
        reported = person("part_d_lis_reported_first_deemed_month", period)
        known = (reported > 0) & (reported <= MONTHS_IN_YEAR)
        first = where(known, reported, first_automatic_month(person, period))
        # A later payment does not cancel an earlier reported qualification.
        for month in period.get_subperiods(MONTH):
            earlier = ~known & (first > month.start.month)
            if not earlier.any():
                break
            supplied = monthly_input(person, month, "msp_eligible")
            if supplied is not None:
                first = where(earlier & supplied, month.start.month, first)

        # The participation proxy applies only without a confirmed award.
        if (first == 0).any():
            proxy = (first == 0) & person("part_d_lis_deemed_eligible", period)
            for month in period.get_subperiods(MONTH):
                if not (proxy & (first == 0)).any():
                    break
                eligible = msp_eligible_in_month(person, month)
                first = where(proxy & (first == 0) & eligible, month.start.month, first)
        return first
