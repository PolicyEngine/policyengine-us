from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    lis_residence_eligible,
    msp_eligibility_proxy,
)


class part_d_lis_deemed_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Deemed eligible for the Medicare Part D low-income subsidy"
    documentation = (
        "Treated as eligible for the full subsidy without an income or "
        "resource test: full-benefit dual eligibles (Title XIX Medicaid enrollees), "
        "Supplemental Security Income recipients, and participants in a "
        "Medicare Savings Program (QMB, SLMB or QI). MSP eligibility in any "
        "month of the year serves as a proxy when participation is "
        "unconfirmed; this route uses the separate Extra Help take-up input. "
        "Deeming lasts at least through December. Before 2015, this proxy uses "
        "supplied MSP eligibility because the modeled screening parameters "
        "are unavailable. Deeming from July through December also applies in "
        "the following year. This annual flag cannot show the first month "
        "of subsidy eligibility within the year."
    )
    definition_period = YEAR
    reference = (
        # PDF pages 2-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=2",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=3",
    )

    def formula_2006(person, period, parameters):
        in_jurisdiction = lis_residence_eligible(person, period, parameters)
        if not in_jurisdiction.any():
            return in_jurisdiction

        automatic = person("part_d_lis_automatic_enrollment", period)
        carryover = person("part_d_lis_deemed_in_second_half", period.last_year)
        known = automatic | carryover
        if not (in_jurisdiction & ~known).any():
            return in_jurisdiction & known

        # 42 CFR 423.773(c)(2): one deemed month lasts at least until 31 December.
        msp = msp_eligibility_proxy(person, period)
        return in_jurisdiction & (known | msp)
