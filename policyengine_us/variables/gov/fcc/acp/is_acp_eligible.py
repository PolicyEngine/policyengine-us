from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.school_meal_categorical_eligibility_months import (
    covered_months,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_daily_subsidy import (
    _school_meal_tiers_without_household_category,
)


ACP_FREEZE_YEAR = period("2024")


class is_acp_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Affordable Connectivity Program"
    documentation = (
        "For 2024, enter is_acp_eligible as true for a household already "
        "enrolled before February 8, for example through Lifeline in January, "
        "when later benefits obscure that enrollment. Annual Lifeline amounts "
        "cannot date enrollment. Otherwise omit the entry to calculate "
        "eligibility. If any household supplies it, supply it for every "
        "household in the run because blanks count as false."
    )
    definition_period = YEAR
    reference = [
        # 47 U.S.C. 1752(a)(6): ACP qualification, including any Lifeline route.
        "https://uscode.house.gov/us/usc/t47/s1752/#a_6",
        # 47 CFR 54.409(b): Tribal-specific programs add to the standard Lifeline routes.
        "https://www.law.cornell.edu/cfr/text/47/54.409#b",
    ]

    def formula(spm_unit, period, parameters):
        fcc = parameters(period).gov.fcc
        months = period.get_subperiods(MONTH)
        # Both caps expire together. Keep the annual test when no month
        # is payable, since eligibility cannot produce a payment then.
        payable = []
        for month in months:
            amount = parameters(month).gov.fcc.acp.amount
            if amount.standard > 0 or amount.tribal > 0:
                payable.append(month)
        household = spm_unit.household
        is_on_tribal_land = household("is_on_tribal_land", period)
        lifeline_programs = fcc.lifeline.categorical_eligibility
        other_programs = [p for p in lifeline_programs if p != "medicaid_enrolled"]
        qualifying_medicaid = False
        if "medicaid_enrolled" in lifeline_programs:
            # 47 CFR 54.409(a)(2): D.C. Alliance coverage shares the enrollment
            # flag with Medicaid. Check federal status on the enrolled person.
            person = spm_unit.members
            in_dc = person.household("state_code_str", period) == "DC"
            enrolled = person("medicaid_enrolled", period)
            federal_status = person(
                "is_federal_medicaid_immigration_status_eligible", period
            )
            qualifying_medicaid = spm_unit.any(enrolled & (~in_dc | federal_status))
        non_tribal_lifeline_programs = qualifying_medicaid | any_month(
            spm_unit, period, other_programs
        )
        tribal_lifeline_programs = any_month(
            spm_unit, period, fcc.lifeline.tribal_categorical_eligibility
        )
        # 47 CFR 54.409(b): the Tribal list adds to, not replaces, the
        # standard Lifeline programs.
        lifeline_categorically_eligible = non_tribal_lifeline_programs | (
            is_on_tribal_land & tribal_lifeline_programs
        )

        programs = fcc.acp.categorical_eligibility
        check_pell = period == ACP_FREEZE_YEAR and "pell_grant" in programs
        if check_pell:
            programs = [p for p in programs if p != "pell_grant"]
        if 0 < len(payable) < len(months):
            # DA 24-23, para. 21 froze enrollment February 8. Receipt has
            # no day, so count a payable month if open on its first day.
            open_months = [
                month
                for month in payable
                if parameters(month).gov.fcc.acp.enrollment_open
            ]
            # Computed Lifeline can reflect a benefit first received in December.
            entered_lifeline = has_input_for_period(
                spm_unit.simulation, "lifeline", period
            ) & (spm_unit("lifeline", period) > 0)
            receipt_months = [
                (month, (month in open_months) | entered_lifeline) for month in payable
            ]
            meals = "is_approved_for_free_or_reduced_price_school_meals"
            categorically_eligible = _received_during_acp(
                spm_unit,
                period,
                receipt_months,
                [p for p in programs if p not in ("lifeline", meals)],
            )
            if meals in programs:
                approved = spm_unit(meals, period)
                # Count from the first covered month through December, even if the
                # coverage ended with the school year.
                _, covered = covered_months(spm_unit, period, parameters)
                late = (covered > 0) & ~np.isin(
                    covered,
                    [len(months) - months.index(month) for month in open_months],
                )
                exclude = approved & late & ~entered_lifeline
                if exclude.any():
                    tiers = _school_meal_tiers_without_household_category(
                        spm_unit, period, parameters
                    )
                    in_school = spm_unit.members("is_in_k12_school", period)
                    independent = (tiers["breakfast"][1] != "PAID") | (
                        tiers["lunch"][1] != "PAID"
                    )
                    exclude &= ~spm_unit.any(in_school & independent)
                categorically_eligible |= approved & ~exclude
            if "lifeline" in programs:
                categorically_eligible |= (
                    spm_unit("lifeline", period) > 0
                ) & ~lifeline_categorically_eligible
            non_tribal_lifeline_programs = qualifying_medicaid | _received_during_acp(
                spm_unit, period, receipt_months, other_programs
            )
            lifeline_categorically_eligible = non_tribal_lifeline_programs | (
                is_on_tribal_land
                & _received_during_acp(
                    spm_unit,
                    period,
                    receipt_months,
                    fcc.lifeline.tribal_categorical_eligibility,
                )
            )
        else:
            categorically_eligible = any_month(spm_unit, period, programs)

        if check_pell:
            categorically_eligible |= _pell_before_freeze(spm_unit, period)

        fpg_eligible = spm_unit("fcc_fpg_ratio", period) <= fcc.acp.fpg_limit
        # Annual qualification does not exclude EBB; the payment formula
        # applies the exclusion within funded EBB months.
        return categorically_eligible | fpg_eligible | lifeline_categorically_eligible


def _pell_before_freeze(spm_unit, period):
    # 47 USC 1752(a)(6)(C): the current award year at the February
    # freeze was 2023–24. Never infer receipt from a computed prior grant.
    answer = spm_unit("acp_pell_grant_before_freeze", period)
    receipt = answer.possible_values
    proxy = spm_unit.any(spm_unit.members("pell_grant", period) > 0)
    if has_input_for_period(spm_unit.simulation, "pell_grant", period.last_year):
        # A zero can be padding for another household's input.
        proxy |= spm_unit.any(spm_unit.members("pell_grant", period.last_year) > 0)
    return where(answer == receipt.UNREPORTED, proxy, answer == receipt.YES)


def _received_during_acp(spm_unit, period, receipt_months, programs):
    # Annual records give no month of receipt. Restrict only the monthly
    # amounts and receipt flags on the three FCC lists.
    monthly = {
        "wic",
        "receives_wic",
        "snap",
        "receives_snap",
        "ssi",
        "receives_ssi",
        "receives_tanf",
    }
    annual_programs = [p for p in programs if p not in monthly]
    monthly_programs = [p for p in programs if p in monthly]
    received = add(spm_unit, period, annual_programs) > 0
    for month, counts in receipt_months:
        received |= counts & (add(spm_unit, month, monthly_programs) > 0)
    return received
