from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def sc_liheap_award(spm_unit, period, parameters, amounts, fuel_amount):
    """Return a seasonal nonemergency award from the supplied amount schedule.

    Heating and cooling share the household supplements and the mixed-status
    proration. Each season has its own amounts and maximum; only heating adds
    a fuel supplement, passed as fuel_amount.
    """
    p = parameters(period).gov.states.sc.oeo.liheap.payment
    income = spm_unit("sc_liheap_countable_income", period)
    size = spm_unit("sc_liheap_household_size", period)
    # The accepted plan's 30% governs over the older matrix's 70%. Both are shares
    # of the income limit: OEO's draft guide writes "30 of 60 percent of the SMI"
    # and "SMI is 60% of the State's Median Income".
    # The plans use 100% of the poverty guideline in 2023, 70% of the income
    # limit in 2024 and 30% of the limit from 2025 on.
    limit = spm_unit("sc_liheap_income_limit", period)
    low_income_limit = p.low_income_limit_rate * limit.astype(np.float64)
    if p.low_income_fpg_rate > 0:
        # The plan for program year 2023 drew the line at the poverty guideline.
        lag = parameters(period).gov.states.sc.oeo.liheap.eligibility.fpg_year_lag
        state_group = spm_unit.household("state_group_str", period)
        guideline = fpg(size, state_group, period, parameters, year_lag=lag)
        low_income_limit = p.low_income_fpg_rate * guideline
    # Whole cents, so that an income of exactly the limit counts.
    low_income = np.rint(income.astype(np.float64) * 100) <= np.rint(
        low_income_limit * 100
    )
    person = spm_unit.members
    age = person("age", period)
    # OEO's 2024 guide leaves state-placed foster children out of the household
    # and counts only eligible members for the itemized supplements.
    member = ~person("is_in_foster_care", period.first_month)
    eligible = member & person("is_citizen_or_legal_immigrant", period)
    elderly = spm_unit.any(eligible & (age >= p.ages.elderly_min))
    child = spm_unit.any(eligible & (np.floor(age) <= p.ages.child_max))
    disabled = spm_unit.any(eligible & person("is_disabled", period))
    veteran = spm_unit.any(eligible & person("is_veteran", period))
    # The plan measures home-energy utilities; aggregate existing heating and
    # electric bills, excluding water, sewer, trash, phone and separate cooking
    # fuel. Annual expenses approximate current monthly bills. Both plans set no
    # differing policy for renters with utilities in the rent (items 2.3 and
    # 3.3), and OEO's household definition counts "undesignated payments for
    # energy in the form of rent", so the energy part of the rent counts too.
    cost = add(spm_unit, period, p.energy_cost_sources)
    high_burden = (cost > 0) & (cost >= income * p.burden_rate)
    if period.start.year >= 2026:
        # "20% or more of income": whole cents, so that exactly 20% counts.
        bills = [
            np.rint(spm_unit(source, period).astype(np.float64) * 100)
            for source in p.energy_cost_sources
        ]
        cost_cents = np.sum(bills, axis=0)
        income_cents = np.rint(income.astype(np.float64) * 100)
        rate = np.rint(p.burden_rate * 1_000_000)
        high_burden = (cost_cents > 0) & (cost_cents * 1_000_000 >= income_cents * rate)
    a = amounts
    amount = (
        a.base
        + a.elderly * elderly
        + a.child * child
        + a.disabled * disabled
        + a.veteran * veteran
        + a.low_income * low_income
        + a.high_burden * high_burden
        + fuel_amount
    )
    # Local funding and priority decisions are not represented. The state
    # schedule does not impose a general benefit-to-bill cap.
    # The plans state each season's maximum; that season's amounts sum to
    # exactly it.
    award = min_(amount, a.maximum)
    # A mixed-status award is the total benefit / all household members x
    # eligible members; both counts leave out state-placed foster children.
    # An eligible unit always has a member, so the floor only avoids dividing by zero.
    return award * size / max_(spm_unit.sum(member), 1)


class sc_liheap(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Carolina LIHEAP regular heating assistance"
    unit = USD
    definition_period = YEAR
    defined_for = "sc_liheap_eligible"
    reference = (
        # PDF pages 8-9
        "https://oeo.sc.gov/managedsites/prd/oeo/documents/2026%20LIHEAP%20State%20Plan.pdf#page=8",
        # PDF pages 4,8-9,26
        "https://liheapch.acf.gov/docs/2027/state-plans/SC_Plan_2027.pdf#page=4",
        "https://liheapch.acf.gov/docs/2026/benefits-matricies/SC_BenefitMatrix_2026.pdf#page=2",
        # PDF pages 311-312,338,529,537,546
        "https://oeo.sc.gov/managedsites/prd/oeo/documents/2026%20South%20Carolina%20LIHEAP%20Model%20Plan%20w%20Attachments.pdf#page=311",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.oeo.liheap.payment
        fuel = spm_unit("heating_type", period)
        fuel_supplement = np.isin(fuel.decode_to_str(), p.supplement_fuels)
        award = sc_liheap_award(
            spm_unit, period, parameters, p.amounts, p.amounts.fuel * fuel_supplement
        )
        # FY2026 plan item 11.5 allows two services, so heating is paid with
        # cooling. FY2027 plan items 1.1 and 11.5 allow one service in the
        # calendar year; a household that takes it in the cooling season
        # receives no heating award.
        if p.max_awards > 1:
            return award
        cooling_service = spm_unit("sc_liheap_cooling_season_service", period)
        return award * ~cooling_service
