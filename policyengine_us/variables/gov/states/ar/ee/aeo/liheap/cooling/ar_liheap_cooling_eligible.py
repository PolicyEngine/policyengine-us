from policyengine_us.model_api import *


class ar_liheap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Eligible for Arkansas LIHEAP summer regular cooling assistance"
    defined_for = StateCode.AR
    reference = (
        # FY2026 state plan sections 3.1-3.3: the heating income chart and an
        # energy burden; no asset test.
        # PDF pages 12-13
        "https://liheapch.acf.gov/docs/2026/state-plans/AR_Plan_2026.pdf#page=12",
        # FY2027 state plan sections 3.1-3.3, the same rules.
        # PDF pages 12-13
        "https://liheapch.acf.gov/docs/2027/state-plans/AR_Plan_2027.pdf#page=12",
        # FFY 2026 manual section 2.1: "Only electric benefits are available
        # during the Summer Program." Sections 4.8-4.8.3 and figures 7-9: the
        # energy burden of a household that receives a utility bill, lives in
        # subsidized housing or has utilities included in the rent.
        # PDF pages 20, 54-56
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=54",
        # FFY 2025 manual sections 2.1 and 4.8-4.8.3, the same rules.
        # PDF pages 29, 63-64
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=29",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("ar_liheap_household_size", period)
        income = spm_unit("ar_liheap_countable_income", period)
        income_limit = spm_unit("ar_liheap_income_limit", period)
        # Plan item 3.3 (page 13) and manual section 4.8.1 (page 54) find an
        # energy burden in a utility bill the household receives, and summer
        # pays electric benefits only, so the household's own electric bill is
        # enough. No Arkansas text asks for a cooling cost, so
        # has_cooling_expense is not read.
        # A household in subsidized housing whose bill a stipend or allowance
        # reimburses shows a burden when the subsidy "does not cover the entire
        # utility bill or cannot be applied toward the utility expense eligible
        # for a LIHEAP benefit" (section 4.8.2, page 55). No input says which
        # bills a subsidy can be applied to, so hud_utility_allowance cannot
        # decide the test and is not read: a subsidized household with its own
        # electric bill is assumed to show a burden, even where the subsidy
        # covers every bill and the manual would deny it (figure 8, page 56).
        pays_electric_bill = spm_unit("pre_subsidy_electricity_expense", period) > 0
        # Plan item 3.3 also makes unsubsidized renters with utilities included
        # in the rent eligible.
        subsidized = spm_unit.household("is_in_public_housing", period) | spm_unit(
            "receives_housing_assistance", period
        )
        utilities_in_rent = ~spm_unit.household("tenant_pays_utilities", period) & (
            add(spm_unit, period, ["rent"]) > 0
        )
        responsible = pays_electric_bill | (utilities_in_rent & ~subsidized)
        return (size > 0) & (income <= income_limit) & responsible
