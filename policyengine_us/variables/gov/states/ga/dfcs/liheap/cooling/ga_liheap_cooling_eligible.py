from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.liheap.eligibility._ga_liheap_housing import (
    ga_liheap_has_direct_payment_route,
)


class ga_liheap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Eligible for Georgia LIHEAP regular cooling assistance"
    defined_for = StateCode.GA
    reference = (
        # FY2026 state plan sections 3.1-3.5: 60% of state median income, no
        # additional eligibility requirements, no asset test, the first 30 days
        # for older and homebound residents, and the account-credit rule.
        # PDF pages 10-11
        "https://liheapch.acf.gov/docs/2026/state-plans/GA_Plan_2026.pdf#page=10",
        # FY2027 state plan sections 3.1-3.5, the same answers.
        # PDF pages 10-11
        "https://liheapch.acf.gov/docs/2027/state-plans/GA_Plan_2027.pdf#page=10",
        # PAMMS chapter 100, export dated 2026-11-04: cooling applicants "must
        # meet the eligibility requirements set forth for the current fiscal
        # year's Heating Program", and households must "be responsible for paying
        # the cost of energy for the household or can verify an energy burden".
        "https://pamms.dhs.ga.gov/dfcs/_exports/liheap.pdf#page=4",
        # Manual revised November 2023: applicants "who receive a vendor
        # bill/statement from their energy source are eligible for assistance"
        # (section 101.2), cooling is paid "to the electric vendor" (section
        # 101.4B), and the energy burden table (section 1701.1).
        # PDF pages 9-10, 115
        "https://liheapch.acf.gov/docs/2025/manuals/GA_Manual_2025.pdf#page=9",
        # Cooling FAQ: heating and cooling "adhere to the same eligibility
        # guidelines"; applicants bring a "current electric bill and heating
        # bill".
        # PDF pages 1-2
        "https://dfcs.georgia.gov/document/document/liheap-cooling-faq-fy2022/download#page=1",
        # January 2022 manual section 1300.2 pays "eligible individuals whose
        # heating or cooling costs are included in their rent and designated as a
        # separate cost"; the rental agreement is assumed to designate it, as
        # heating assumes the agreement is verified. The energy burden table, which the
        # November 2023 revision repeats, finds a burden where the applicant
        # "pays a vendor directly for utilities", subsidized or not and with or
        # without a utility allowance, and pays unsubsidized rent that includes
        # heat and electric directly to the applicant.
        # PDF pages 70, 89
        "https://liheapch.acf.gov/sites/default/files/webfiles/docs/2023/manuals/GA_PolicyManual_2023.pdf#page=70",
        # DHS 2026 cooling release: applicants provide the "Most recent cooling
        # bill or statement of service from their energy providers".
        "https://dhs.georgia.gov/press-releases/2026-04-06/liheap-cooling-open",
    )

    def formula(spm_unit, period, parameters):
        # Heating's household size and income tests apply. The energy burden is
        # responsibility for the cost of energy (PAMMS page 4), which a utility
        # bill documents (manual page 89), or the heating program's direct
        # payment route: unsubsidized rent that includes all utilities. Air
        # conditioning runs on electricity, so the household's own electric bill
        # is the "cooling bill or statement of service" that the DHS release
        # asks for; no Georgia text asks for a cooling cost apart from it.
        # has_cooling_expense still covers a household that reports a cooling
        # cost without the amount of its bill. The burden table gives subsidized
        # households that receive a utility allowance a burden too, so no
        # allowance is subtracted.
        # The matrix prints one cooling amount per level for every main heating
        # fuel, so the fuel does not affect eligibility; paying a home with no
        # heating reads that single cooling cell as covering it.
        # Not modeled: the first 30 days reserved for residents 65 and older and
        # the medically homebound (plan items 3.3 and 3.4), funding on a
        # "first-come, first-served basis until all funds are exhausted" (DHS
        # 2026 release) and targeting when funding is too limited (PAMMS
        # page 4). The household's account is assumed to meet the $1,000
        # account-credit rule (plan item 3.5).
        pays_electric_bill = spm_unit("pre_subsidy_electricity_expense", period) > 0
        cooling_cost = spm_unit("has_cooling_expense", period)
        all_utilities_in_rent = ga_liheap_has_direct_payment_route(spm_unit, period)
        return (
            (spm_unit("ga_liheap_household_size", period) > 0)
            & spm_unit("ga_liheap_income_eligible", period)
            & (pays_electric_bill | cooling_cost | all_utilities_in_rent)
        )
