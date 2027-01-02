from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    annual_assessment,
    posted_limit,
    reported_amount,
)


class md_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maryland Child Care Scholarship (CCS) income eligible"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-21.pdf#page=2",
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.03",
        # PDF pages 4, 20-21
        "https://mgaleg.maryland.gov/meeting_material/2026/w&m%20-%20134146885147130127%20-%20Briefing%20materials.pdf#page=4",
        "https://mgaleg.maryland.gov/2022RS/Chapters_noln/CH_525_hb0995E.pdf#page=1",
        "https://web.archive.org/web/20261009215322/https://earlychildhood.marylandpublicschools.org/child-care-providers/child-care-scholarship-program",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.md.msde.ccs.income
        year = period.this_year
        size = spm_unit("spm_unit_size", year)
        state = spm_unit.household("state_code_str", year)

        # Maryland holds the SMI base year on its own schedule (MSDE Feb 4, 2026
        # W&M briefing slide 21): FY2019-2022 used 2018 SMI and FY2023-2024 used
        # 2021 SMI. The scales MSDE posts moved continuing families to the
        # federal fiscal 2025 median on April 22, 2024 and new applicants on
        # December 15, 2024, and MSDE still posts both scales in October 2026.
        def annual_smi(freeze_in_effect, frozen_year):
            if freeze_in_effect:
                return smi(size, state, f"{frozen_year}-10-01", parameters), False
            median = smi(size, state, year, parameters)
            if has_input_for_period(spm_unit.simulation, "hhs_smi", year):
                reported, supplied = reported_amount(spm_unit, "hhs_smi", year)
                # The size factors leave binary noise: 0.52 + 0.16 x 2 is
                # 0.8400000000000001. A median differs from a cent on, unless
                # it is the median in whole dollars, as MSDE prints it.
                different = (
                    supplied
                    & (np.rint(reported * 100) != np.rint(median * 100))
                    & (reported != np.rint(median))
                )
                return where(supplied, reported, median), different
            return median, False

        initial_smi, initial_override = annual_smi(
            p.smi_freeze_in_effect, p.smi_frozen_year
        )
        continuation_smi, continuation_override = annual_smi(
            p.continuation_smi_freeze_in_effect, p.continuation_smi_frozen_year
        )
        enrolled = spm_unit("md_ccs_enrolled", period)
        annual_limit = where(
            enrolled,
            continuation_smi * p.smi_rate.continuation,
            initial_smi * p.smi_rate.initial,
        )
        # MSDE includes income at the printed dollar limit on each scale.
        printed = posted_limit(spm_unit, period, p)
        override = where(enrolled, continuation_override, initial_override)
        annual_limit = where((printed > 0) & ~override, printed, annual_limit)
        annual_income = annual_assessment(
            spm_unit, period, parameters, for_eligibility=True
        )
        # Compare annual ten-thousandths of a dollar. Both percentage factors
        # retain their full precision without binary noise at equality.
        return np.rint(annual_income * 10_000) <= np.rint(annual_limit * 10_000)
