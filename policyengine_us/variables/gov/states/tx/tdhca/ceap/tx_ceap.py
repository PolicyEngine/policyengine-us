from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg as poverty_guideline


def ceap_qualified(spm_unit, period, parameters):
    person = spm_unit.members
    entered = reported(person, "is_citizen_or_legal_immigrant", period)
    qualified = person("is_citizen_or_legal_immigrant", period)
    # 8 USC 1641(b)(8), Pub. L. 118-42: COFA residents qualified on
    # March 9. Use the year-end list for the indivisible annual benefit.
    date = period.stop if period.start.year == 2024 else period
    p = parameters(date).gov.dhs.immigration
    status = person("immigration_status", period).decode_to_str()
    by_status = (status == "CITIZEN") | np.isin(status, p.qualified_noncitizen_status)
    return where(entered, qualified, by_status)


def ceap_fpg(spm_unit, period, parameters, qualified):
    # Keep the full household guideline through 2023. The FY 2023 plan
    # is silent on mixed household size, and the FY 2024–26 plans and
    # current 10 TAC 6.309(c) do not establish the rule for earlier years.
    guideline = spm_unit("spm_unit_fpg", period)
    if period.start.year < 2024:
        return guideline
    # 10 TAC 6.309(c)(1)-(2): in mixed households all adults' income
    # counts, but only qualified members determine the guideline.
    size = spm_unit.sum(qualified)
    mixed = (size > 0) & spm_unit.any(~qualified)
    if not np.any(mixed):
        return guideline
    group = spm_unit.household("state_group_str", period)
    return where(
        mixed, poverty_guideline(max_(size, 1), group, period, parameters), guideline
    )


class tx_ceap(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas Comprehensive Energy Assistance Program (CEAP) benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "tx_ceap_eligible"
    reference = (
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/ceap/docs/24-LIHEAP-Plan.pdf#page=11",
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/docs/25-LIHEAP-Plan-DRAFT_0.pdf",
        "https://liheapch.acf.gov/docs/2026/state-plans/TX_Plan_2026.pdf#page=16",
        # PDF pages 10, 16
        "https://liheapch.acf.gov/docs/2027/state-plans/TX_Plan_2027.pdf#page=10",
        # 10 TAC 6.309(i)(1)(B)-(C): bill limit for non-vulnerable households.
        "https://www.law.cornell.edu/regulations/texas/10-Tex-Admin-Code-SS-6-309",
        "https://web.archive.org/web/2024/https://www.sos.state.tx.us/texreg/archive/November262021/Adopted%20Rules/10.COMMUNITY%20DEVELOPMENT.html",
        # TDHCA CEAP FAQ, PDF pages 4, 6-7: six months, propane deliveries
        # and priority for the fuel source with the highest bills.
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/ceap/docs/CEAP-FAQ_0.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.tdhca.ceap.utility_assistance

        income = spm_unit("tx_ceap_countable_income", period)
        qualified = ceap_qualified(spm_unit, period, parameters)
        fpg = ceap_fpg(spm_unit, period, parameters, qualified)

        # Determine FPG ratio for income bracket
        fpg_ratio = where(fpg > 0, income / fpg, 0)

        # Maximum utility assistance by income bracket
        # per 10 TAC 6.309(e).
        max_amount = select(
            [
                fpg_ratio <= p.income_bracket.low,
                fpg_ratio <= p.income_bracket.mid,
            ],
            [
                p.max_amount.low_income,
                p.max_amount.mid_income,
            ],
            default=p.max_amount.high_income,
        )

        # Utility Assistance pays bills for up to two fuel sources, the largest
        # first (10 TAC 6.309(i)(1)(B)-(C) and the TDHCA CEAP FAQ).
        fuel_bills = np.sort(
            [spm_unit(fuel, period) for fuel in p.fuel_sources], axis=0
        )
        energy_expenses = np.sum(fuel_bills[-int(p.max_fuel_sources) :], axis=0)

        # Per 10 TAC 6.309(i)(1)(B)-(C), Vulnerable Population Households
        # can receive benefits for all remaining bills in the program year,
        # while other households are limited to six bills. Bills are
        # monthly, so the limit covers that share of annual energy costs. The
        # TDHCA CEAP FAQ counts two fuels paid for one month as one
        # month's payment, so the share applies to both fuels together.
        vulnerable = spm_unit("tx_ceap_vulnerable_household", period)
        bill_share = min_(p.non_vulnerable_bill_limit / MONTHS_IN_YEAR, 1)
        payable_expenses = where(
            vulnerable, energy_expenses, energy_expenses * bill_share
        )

        return where(spm_unit.any(qualified), min_(max_amount, payable_expenses), 0)
