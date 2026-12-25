from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    lis_residence_eligible,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


class part_d_lis_deemed_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Deemed eligible for the Medicare Part D low-income subsidy"
    documentation = (
        "Treated as eligible for the full subsidy without an income or "
        "resource test: full-benefit dual eligibles (Title XIX Medicaid enrollees), "
        "Supplemental Security Income recipients, and participants in a "
        "Medicare Savings Program (QMB, SLMB or QI). Current MSP eligibility "
        "serves as a proxy when participation is unconfirmed; this route uses "
        "the separate Extra Help take-up input. Before 2015, this proxy uses "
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

        if period.start.year < FIRST_MODELED_YEAR:
            # Modeled MSP eligibility needs federal Medicaid screening parameters.
            msp = person.filled_array(False)
            for month in period.get_subperiods(MONTH):
                reported = monthly_input(person, month, "msp_eligible")
                if reported is not None:
                    msp |= reported
        else:
            # 42 CFR 423.773(c)(2): one deemed month lasts at least until 31 December.
            msp = any_month(person, period, ["msp_eligible"])
        return in_jurisdiction & (known | msp)
