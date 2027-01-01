from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium_by_month import (
    premium_input,
)
from policyengine_us.variables.gov.aca.slspc.aca_ptc_slcsp import benchmark_premium


def state_premium(tax_unit, period, parameters):
    months = period.get_subperiods(MONTH)
    federal = np.stack([tax_unit("slcsp", month) for month in months]).astype(
        np.float64
    )
    p = parameters(period).gov.states.wa.wahbe.cascade_care_savings
    if not p.in_effect:
        return federal

    person = tax_unit.members
    members = person("wa_cascade_care_savings_member_eligible", period)
    entered = reported(person, "pays_aca_premium", period)
    reprice = (federal.sum(axis=0) == 0) & tax_unit.any(
        members & ~entered & ~person("is_aca_ptc_immigration_status_eligible", period)
    )
    members = members & (~entered | person("pays_aca_premium", period))
    if not reprice.any():
        return federal
    coverage = add(person, period, parameters(period).gov.aca.ineligible_coverage)
    reprice &= ~tax_unit.any(members & (coverage > 0))
    category = tax_unit("selected_marketplace_plan_category", period)
    bronze = category == category.possible_values.BRONZE
    if not reprice.any():
        return federal

    # Price members together so only the three oldest children count.
    prices = np.stack(
        [
            benchmark_premium(tax_unit, month, parameters, members, members)
            for month in months
        ]
    ).astype(np.float64)
    # A silver plan can be entered as a share of the benchmark price.
    ratio = tax_unit("selected_marketplace_plan_benchmark_ratio", period)
    prices *= where(bronze, 1, min_(ratio, 1))
    return where(reprice, prices, federal)


def entered_plan_premium(tax_unit, period, benchmarks, parameters):
    # Calculating a plan price would read enrollment, which depends on this aid.
    annual = premium_input(tax_unit, "selected_marketplace_plan_premium_proxy", period)
    monthly = np.stack(
        [
            premium_input(
                tax_unit, "monthly_selected_marketplace_plan_premium_proxy", month
            )
            for month in period.get_subperiods(MONTH)
        ]
    )
    # PY2027 Section 4(2)(c): use the bronze quote for an unpriced
    # month. A zero quote counts only on the return that supplied it.
    p = parameters(period).gov.states.wa.wahbe.cascade_care_savings
    category = tax_unit("selected_marketplace_plan_category", period)
    bronze = category == category.possible_values.BRONZE
    if p.bronze_plan_qualifies and bronze.any():
        for index, month in enumerate(period.get_subperiods(MONTH)):
            quoted = reported(tax_unit, "lcbp", month)
            if quoted.any():
                monthly[index] = where(
                    bronze & quoted & (monthly[index] < 0),
                    tax_unit("lcbp", month),
                    monthly[index],
                )
    prices = where(monthly >= 0, min_(monthly, benchmarks), benchmarks)
    return annual, prices, monthly


class wa_cascade_care_savings(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Washington Cascade Care Savings"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/rcw/default.aspx?cite=43.71.110",
        # Final PY2026 policy: Section 5(1)(c) (per-member build-up) and 5(1)(d)
        # (the household cap), p.14; Attachment 1, p.3, lists the benchmark
        # premium expectation among the concepts "not included in the final
        # policy".
        "https://www.wahbexchange.org/content/dam/wahbe-assets/materials/collateral/cc/FinalPY2026CascadeCareSavingsPolicy_Combined.pdf#page=14",
        "https://www.wahbexchange.org/content/dam/wahbe-assets/materials/collateral/cc/FinalPY2026CascadeCareSavingsPolicy_Combined.pdf#page=3",
        # Final PY2026 PMPM methodology (memo of 2025-09-30): the $55 and $250
        # amounts on p.1, Wakely's 2025-vs-2026 exhibit on p.7.
        "https://www.wahbexchange.org/content/dam/materials/communications/legislative/2025/WAHBE_Final_PY_2026_Cascade_Care_Savings_Maximum_Per_Member_Per_Month_Methodology.pdf#page=1",
        # PY2027 amounts memo of 2026-10-01: $35 and $20 PMPM with federal
        # subsidies, split at 200% FPL, and $185 PMPM without.
        "https://www.wahbexchange.org/content/dam/materials/communications/legislative/2026/PY-2027-CCS-PMPM-MethodologyMemo.pdf#page=1",
        # Final PY2027 policy: Section 5(1)(b)-(c) (the amounts and the
        # per-member build-up), p.6, and Section 5(1)(d) (the household cap,
        # unchanged from PY2026), p.7.
        # PDF pages 6-7
        "https://www.wahbexchange.org/content/dam/materials/communications/policy/2026/Final_PY_2027_Cascade_Care_Savings_Policy.pdf#page=6",
    )
    documentation = (
        "Washington's state premium assistance program (branded Cascade Care "
        "Savings), administered by the Washington Health Benefit Exchange. The "
        "household base amount sums each eligible member's annual per-member "
        "amount, keyed by federal-subsidy status and, for members with federal "
        "subsidies from PY2027, by income. PY2026: $55 PMPM for Group 1 "
        "members with federal subsidies and $250 PMPM for Group 2 and Group 3 "
        "members without. PY2027: $35 PMPM with federal subsidies when the "
        "tax unit's income is at or below 200% of the federal poverty line, "
        "$20 PMPM above it, and $185 PMPM without federal subsidies. The "
        "cap (Policy Section 5(1)(d)) limits the amount to the lesser of the "
        "household's net premium after the federal premium tax credit and "
        "the net premium its eligible members would pay in the county's "
        "lowest-cost Cascade Care Silver plan. There is NO benchmark premium "
        "expectation: the final PY2026 policy's Attachment 1 lists it among "
        "the concepts 'included in the final draft ... but not included in "
        "the final policy', and Section 5 as adopted subtracts nothing from "
        "the residual. "
        "The annual federal benchmark (SLCSP) approximates the county's "
        "lowest-cost Cascade Care Silver premium and can overstate it. Only "
        "when the return's annual benchmark is zero and immigration status "
        "bars an eligible member from the federal credit does Washington "
        "price all eligible members together for all twelve months. It keeps "
        "the federal benchmark if any eligible member has other coverage or "
        "each status-barred member reports a payer flag for the year. An entered annual "
        "plan price takes precedence. Otherwise each reported monthly price "
        "limits that month's aid, with the benchmark filling missing months. "
        "The cap subtracts the federal credit from the lower price "
        "and floors the result at zero. If all buyers report the same number "
        "of family Medicaid months, prices, credit and aid leave them out. "
        "The Cascade "
        "standard-plan enrollment requirement is treated as met by any "
        "otherwise-eligible Marketplace enrollee (a takeup-style "
        "approximation), and enrollment is assumed for every other month. "
        "Cascade Care Savings is excluded from "
        "federal gross income under the general welfare exception, so it is "
        "not routed through taxable income, and it is paid monthly to issuers "
        "rather than as a tax credit, so no reconciliation or tax-return "
        "interaction is modeled."
    )

    def formula(tax_unit, period, parameters):
        # Household base amount: sum of each eligible member's annualized
        # per-member PMPM amount (already keyed by federal-subsidy group).
        base_annual = add(tax_unit, period, ["wa_cascade_care_savings_member_amount"])
        # Section 5(1)(d) limits both net premiums by the same available credit.
        # An entered price already leaves out months of family Medicaid.
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
        benchmarks = state_premium(tax_unit, period, parameters)
        premium = benchmarks.sum(axis=0) * share
        plan, prices, monthly = entered_plan_premium(
            tax_unit, period, benchmarks, parameters
        )
        # Without dates for family Medicaid, retain the annual calculation
        # unless the premium schedule identifies the Marketplace months.
        complete = (monthly >= 0).all(axis=0)
        aligned = complete & (
            (monthly > 0).sum(axis=0) == np.rint(share * MONTHS_IN_YEAR)
        )
        premium = where(
            (plan < 0) & complete,
            min_(premium, monthly.sum(axis=0, dtype=float)),
            premium,
        )
        premium = where(plan >= 0, min_(premium, plan), premium)
        aca_ptc = tax_unit("aca_ptc_for_marketplace_months", period)
        cap = max_(0, premium - aca_ptc)
        annual = min_(base_annual, cap)
        dated = (plan < 0) & (monthly >= 0).any(axis=0) & ((share == 1) | aligned)
        months = max_(1, MONTHS_IN_YEAR * share)
        # Spread a reported annual credit. For a calculated credit, match
        # each month's benchmark to that month's plan (26 CFR 1.36B-3(d)).
        credit = aca_ptc / months
        calculate = dated & (aca_ptc > 0) & ~reported(tax_unit, "aca_ptc", period)
        if calculate.any():
            income = max_(0, tax_unit("aca_magi", period)).astype(np.float64)
            rate = tax_unit("aca_required_contribution_percentage", period)
            contribution = income * rate / MONTHS_IN_YEAR
            benchmark = np.stack(
                [
                    tax_unit("aca_ptc_slcsp", month)
                    for month in period.get_subperiods(MONTH)
                ]
            )
            credit = where(calculate, max_(0, benchmark - contribution), credit)
        net = max_(0, prices - credit)
        awards = min_(base_annual / months, net)
        annual = where(dated, awards.sum(axis=0), annual)
        eligible = tax_unit("wa_cascade_care_savings_eligible", period)
        return where(eligible, annual, 0)
