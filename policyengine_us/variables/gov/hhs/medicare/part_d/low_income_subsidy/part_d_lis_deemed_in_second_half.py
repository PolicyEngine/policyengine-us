from policyengine_us.model_api import *
from policyengine_us.tools.general import earliest_input_year
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    first_deemed_month,
    lis_residence_eligible,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)


class part_d_lis_deemed_in_second_half(Variable):
    value_type = bool
    entity = Person
    label = "Deemed eligible for Extra Help between July and December"
    documentation = (
        "Deeming in the second half of a year carries into the next year. "
        "Supply the determination if it is known. The default uses annual "
        "Medicare and full-benefit Medicaid enrollment and July through "
        "December SSI receipt, confirmed section 1619(b) status, or reported MSP payments. "
        "Annual SSI receipt reports and annual SSI or MSP totals leave dates unknown."
    )
    definition_period = YEAR
    reference = (
        # PDF pages 2-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=2",
        # PDF pages 2-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=2",
    )

    def formula_2006(person, period, parameters):
        first_input_year = earliest_input_year(person.simulation)
        if first_input_year is None or first_input_year > period.start.year:
            return person.filled_array(False)
        in_jurisdiction = lis_residence_eligible(person, period, parameters)
        medicare = person("medicare_enrolled", period) & in_jurisdiction
        if not medicare.any():
            return medicare
        second_half = period.start.offset(6, MONTH).period(MONTH, 6)
        # A reported first determination in this half establishes carryover
        # even without a separately reported payment.
        reported = annual_input(person, period, "part_d_lis_first_deemed_month")
        dated = first_deemed_month(person, second_half, dated_only=True) > 0
        if reported is not None:
            dated = dated | (
                (reported >= second_half.start.month) & (reported <= MONTHS_IN_YEAR)
            )
        return medicare & dated
