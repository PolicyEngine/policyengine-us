from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_joint_return_refund_only import (
    turns_down_federal_credit,
)
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium_by_month import (
    premium_input,
)


def federal_credit_abolished(parameters, period):
    ab = getattr(parameters(period).gov, "abolitions", None)
    return ab is not None and "aca_ptc" in ab and bool(ab["aca_ptc"])


def monthly_assistance(covered, price, credit, minimum):
    # The reform leaves the minimum unpaid by the federal credit, even
    # when the benchmark would otherwise cover the entire Silver premium.
    if minimum.in_effect:
        credit = min_(credit, max_(0, price - minimum.amount))
    return where(covered, max_(0, price - credit), 0)


class ct_covered_connecticut(Variable):
    value_type = float
    entity = TaxUnit
    label = "Covered Connecticut Program premium assistance"
    unit = USD
    definition_period = YEAR
    defined_for = "ct_covered_connecticut_eligible"
    reference = (
        "https://www.cga.ct.gov/2021/act/pa/pdf/2021PA-00002-R00SB-01202SS1-PA.pdf#page=22",
        "https://www.cga.ct.gov/2021/act/pa/pdf/2021PA-00002-R00SB-01202SS1-PA.pdf#page=24",
        # C.G.S. 19a-754c, 2023 revision, the text for 2023 through 2025.
        "https://www.cga.ct.gov/2023/pub/chap_368dd.htm#sec_19a-754c",
        # PDF pages 706-709 (and 155-157): Public Act 26-68, Sec. 462,
        # re-enacting C.G.S. 19a-754c. Subsection (b)(1) on page 706 (fully
        # subsidized premium coverage), (c) on page 708 (dental and
        # non-emergency medical transportation optional from January 1,
        # 2027) and (e) on page 709 (not income for the personal income
        # tax). Sec. 130 of the same act (effective July 1, 2026, pages
        # 155-157) re-enacts subsections (a) to (c) with the earlier text,
        # which keeps those services mandatory; the Office of Legislative
        # Research (2026-R-0094, page 10) reads Sec. 462's narrowing as the
        # law. The model values neither service, so the conflict changes no
        # result.
        "https://www.cga.ct.gov/2026/ACT/PA/PDF/2026PA-00068-R00SB-00001-PA.PDF#page=706",
        "https://portal.ct.gov/dss/health-and-home-care/covered-connecticut-program",
        # Who gets Temporary Premium Assistance in 2026 and 2027.
        "https://help.accesshealthct.com/en_US/premium-assistance",
    )
    documentation = (
        "Covered Connecticut pays what the federal advance premium tax credit "
        "leaves of the chosen Silver plan's premium for eligible enrollees at "
        "or below 175% of the federal poverty line. The model multiplies the "
        "coverage family's annualized benchmark premium (aca_ptc_slcsp) by "
        "selected_marketplace_plan_benchmark_ratio. The benchmark leaves out "
        "an enrollee who is not eligible for the federal subsidies because "
        "they can be claimed on another return. Without a ratio entry, without "
        "take-up or for a bronze plan, the model uses the benchmark premium. "
        "Reported months of family Medicaid come off. So do months entered at "
        "$0 in monthly_selected_marketplace_plan_premium_proxy, including at "
        "the benchmark when the quoted prices agree with it. For partial-year "
        "coverage, entered monthly coverage-family premiums take precedence. "
        "Monthly coverage-family premiums entered as positive amounts for "
        "all twelve months are not read. If any covered "
        "month lacks a positive benchmark, the annual estimate applies. "
        "A cheaper plan can cost less than the credit, so the model floors "
        "the remaining premium at zero. When only some "
        "members with the credit qualify, the model estimates their share "
        "using their benchmark premiums. In 2026 and 2027, unless the "
        "federal credit is abolished, it keeps the "
        "full benchmark residual even if only one spouse qualifies, regardless "
        "of the plan chosen. This is a known "
        "model limitation. The statute gives no such exception. Temporary "
        "Premium Assistance would cover nearly all of the other members' "
        "share, but the model excludes the whole tax unit if anyone qualifies "
        "for Covered Connecticut. The program also "
        "pays cost-sharing subsidies, which are not modeled here. It has "
        "provided dental and non-emergency medical transportation services; "
        "from January 1, 2027, C.G.S. 19a-754c(c), as amended by Public Act "
        "26-68, Section 462, makes those services optional for the Department "
        "of Social Services. The model does not value them in any year. The "
        "benefits and subsidies are not counted as income for Connecticut "
        "personal income tax purposes (C.G.S. 19a-754c(e), formerly Public Act "
        "21-2, Section 16(d)), so they are not added to Connecticut adjusted "
        "gross income. Covered Connecticut pays nothing on a reported "
        "refund-only joint return while the federal credit exists because "
        "enrollees must use the full "
        "advance credit and reconcile it on their return."
    )

    def formula(tax_unit, period, parameters):
        # The benchmark for the federal coverage family, a MONTH variable that
        # add() annualizes to match the YEAR-period aca_ptc. C.G.S.
        # 19a-754c(b)(1) (Public Act 21-2, Section 16(b)(1), as amended by
        # Public Act 26-68, Section 462) covers only people eligible for
        # premium and cost-sharing subsidies, so an enrollee outside the
        # federal tax family (one who can be claimed on another return) is
        # left out.
        slcsp_annual = add(tax_unit, period, ["aca_ptc_slcsp"])
        aca_ptc = tax_unit("aca_ptc", period)
        # Residual benchmark premium after the federal APTC. The max_(0, ...)
        # floor is defensive and redundant only for the benchmark in the
        # baseline, where aca_ptc never exceeds the benchmark slcsp. A
        # refund-only joint return turns the credit down, so nothing is
        # paid for the benchmark or for the chosen plan.
        refund_only = turns_down_federal_credit(tax_unit, period, parameters)
        residual = where(refund_only, 0, max_(0, slcsp_annual - aca_ptc))
        # C.G.S. 19a-754c(b)(1) fully subsidizes the silver plan in which the
        # members are enrolled. P.A. 22-118, Sec. 252, replaced "the benchmark
        # qualified health plan" with "a qualified health plan". The ratio is
        # the chosen plan's price over the benchmark. Without take-up or
        # with a bronze plan the benchmark stays.
        plan = tax_unit("selected_marketplace_plan_category", period)
        chosen_silver = (plan == plan.possible_values.SILVER) & tax_unit(
            "effective_takes_up_aca", period
        )
        price_ratio = where(
            chosen_silver,
            tax_unit("selected_marketplace_plan_benchmark_ratio", period),
            1,
        )
        # Aid follows the months of coverage. Months of family Medicaid have no
        # dates, so a month already entered at $0 doesn't come off twice.
        months = period.get_subperiods(MONTH)
        monthly_premium = "monthly_selected_marketplace_plan_premium_proxy"
        entered = np.stack(
            [premium_input(tax_unit, monthly_premium, month) for month in months]
        )
        # A default ratio of one can also stand for an unknown plan.
        # Keep that estimate if a positive quote contradicts the benchmark.
        benchmark = np.stack([tax_unit("aca_ptc_slcsp", month) for month in months])
        conflicts = (
            (entered > 0) & (np.rint(entered * 100) != np.rint(benchmark * 100))
        ).any(axis=0)
        use_months = chosen_silver & ((price_ratio != 1) | ~conflicts)
        outside = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
        plan_residual = where(
            refund_only, 0, max_(0, slcsp_annual * price_ratio - aca_ptc) * outside
        )
        family = np.stack(
            [
                premium_input(
                    tax_unit, "monthly_enrolled_coverage_family_premium", month
                )
                for month in months
            ]
        )
        covered = where(family >= 0, family > 0, ~use_months | (entered != 0))
        partial = chosen_silver & ~refund_only & ~covered.all(axis=0)
        if partial.any():
            # IRC 36B(b)(2) subtracts one twelfth of the annual contribution
            # from that month's benchmark. Taking up a monthly credit means
            # filing. A reform that removes the credit leaves nothing to subtract.
            contribution = (slcsp_annual - aca_ptc) / MONTHS_IN_YEAR
            has_credit = aca_ptc > 0
            missing_month = (benchmark == 0).any(axis=0)
            no_credit_amount = False
            varying = np.ptp(benchmark, axis=0) > 0
            if (partial & (varying | missing_month | (aca_ptc == 0))).any():
                # A short benchmark history can exhaust the annual credit
                # even when a covered month has a positive credit.
                required = max_(0, tax_unit("aca_magi", period)) * tax_unit(
                    "aca_required_contribution_percentage", period
                )
                monthly_required = required / MONTHS_IN_YEAR
                # A low month cannot offset another month's credit. When
                # the federal amount already sums monthly credits, its
                # difference from the benchmark understates the contribution.
                monthly_credit = max_(0, benchmark - monthly_required)
                monthly_total = monthly_credit.sum(axis=0, dtype=np.float64)
                use_required = missing_month | (
                    varying & (aca_ptc == monthly_total.astype(aca_ptc.dtype))
                )
                if not federal_credit_abolished(parameters, period):
                    exhausted = (
                        (aca_ptc == 0)
                        & (slcsp_annual <= required)
                        & (monthly_total > 0)
                    )
                    use_required |= exhausted
                    has_credit |= exhausted
                    # An entered credit can leave a stored zero for another
                    # household whose calculated credit would be positive.
                    no_credit_amount = (aca_ptc == 0) & (slcsp_annual > required)
                contribution = where(use_required, monthly_required, contribution)
            credit = where(has_credit, max_(0, benchmark - contribution), 0)
            # Keep the quoted cents when the plan matches the benchmark.
            quoted = use_months & (price_ratio == 1) & (entered >= 0)
            price = where(quoted, entered, benchmark * price_ratio)
            # Allocate a reported annual balance only to unquoted months.
            # A negative premium is missing, including on other tax units.
            annual_family = premium_input(
                tax_unit, "aca_ptc_coverage_family_premium", period
            )
            annual_plan = premium_input(
                tax_unit, "selected_marketplace_plan_premium_proxy", period
            )
            allocate = (
                partial
                & covered
                & (family < 0)
                & ((annual_family >= 0) | ((annual_plan >= 0) & (entered < 0)))
            )
            if allocate.any():
                allocated = np.stack(
                    [
                        tax_unit("aca_ptc_coverage_family_premium_by_month", month)
                        for month in months
                    ]
                )
                price = where(allocate, allocated, price)
            price = where(family >= 0, family, price)
            monthly = monthly_assistance(
                covered,
                price,
                credit,
                parameters(period).gov.contrib.aca.minimum_premium,
            )
            # Undated Medicaid months can only reduce the months left.
            count = covered.sum(axis=0)
            share_outside = min_(1, outside * MONTHS_IN_YEAR / max_(1, count))
            # A benchmark entered for another household can leave this
            # household with zero in a covered month. Keep the annual
            # estimate when the covered months cannot all be priced.
            priced = (~covered | (benchmark > 0)).all(axis=0)
            fraction = where(price_ratio == 1, 1, (entered != 0).mean(axis=0))
            annual = max_(0, slcsp_annual * price_ratio - aca_ptc) * min_(
                fraction, outside
            )
            total = monthly.sum(axis=0) * share_outside
            total = where(no_credit_amount, min_(total, annual), total)
            plan_residual = where(
                partial,
                where(priced, total, annual),
                plan_residual,
            )
        person = tax_unit.members
        has_credit = person("is_aca_ptc_eligible", period)
        qualifies = person("ct_covered_connecticut_eligible_person", period)
        some_qualify = tax_unit.any(qualifies) & tax_unit.any(has_credit & ~qualifies)
        # Known model limitation in 2026 and 2027. The full residual stays
        # when only one spouse qualifies. The model blocks similar Temporary
        # Premium Assistance for the other spouse. The statute has no such
        # exception.
        tpa = parameters(period).gov.states.ct.ahct.temporary_premium_assistance
        if tpa.in_effect and not federal_credit_abolished(parameters, period):
            return where(some_qualify, residual, plan_residual)
        if tpa.in_effect:
            # With no federal credit the share applies to the full premium.
            # Accumulate monthly prices in double precision before dividing.
            premium = np.sum(
                [person("slcsp_age_curve_amount_person", month) for month in months],
                axis=0,
                dtype=np.float64,
            )
        else:
            premium = person("slcsp_age_curve_amount_person", period, options=[ADD])
        credit_premium = tax_unit.sum(premium * has_credit)
        qualifying_premium = tax_unit.sum(premium * qualifies)
        share = np.divide(
            qualifying_premium,
            credit_premium,
            out=np.ones_like(credit_premium),
            where=some_qualify & (credit_premium > 0),
        )
        return plan_residual * share
