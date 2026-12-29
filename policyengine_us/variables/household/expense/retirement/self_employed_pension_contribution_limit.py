from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._elective_deferral_scales import (
    reaches_regular_limit,
)


class self_employed_pension_contribution_limit(Variable):
    value_type = float
    entity = Person
    label = "Self-employed retirement plan contribution limit"
    unit = USD
    documentation = (
        "Largest deduction for the person's own SEP, SIMPLE and qualified "
        "defined contribution plan contributions (Schedule 1 line 16), from "
        "the Pub. 560 Deduction Worksheet for Self-Employed. Plan "
        "compensation for a self-employed person is earned income net of "
        "the plan deduction itself, so the 25% employer rate becomes 20% of "
        "earned income before that deduction, and the 100%-of-compensation "
        "limit caps employer contributions at half of what is left of "
        "earned income after elective deferrals (step 12). The modeled input "
        "does not say which kind of plan the person has, so the limit is the "
        "most a SEP or a qualified defined contribution plan allows: a "
        "profit-sharing plan with a 401(k) arrangement. The worksheet "
        "uses the reported gross deferrals, or all remaining elective "
        "room if the split is unknown (-1). Designated Roth deferrals "
        "count toward compensation and annual additions limits before "
        "being excluded from the deduction. With no "
        "room left, it is the SEP and profit-sharing limit. Catch-up "
        "contributions sit outside the dollar limit. Any catch-up required "
        "to be Roth is excluded from the deduction, and the total never "
        "exceeds earned income. A SEP allows less, so the limit overstates "
        "its deductions. A SIMPLE IRA usually allows less too, but the "
        "contributions don't reduce its compensation, and section 415 "
        "doesn't apply to it. So when deferrals to other employers' plans "
        "leave elective deferral room close to earned income, a SIMPLE IRA "
        "can allow slightly more. A self-employed minister's section "
        "403(b)(9) account can also allow more, since section 404(a)(10) "
        "limits it only by the section 402(g) or 415 limit. Earned income "
        "comes from every business under which a plan is established "
        "(self_employed_pension_earned_income). A sole proprietor is the "
        "employer for all of their own businesses, and one employer's plans "
        "count as one plan for these limits, so the worksheet applies to the "
        "plans' combined contributions and earned income. A partnership is "
        "the employer of its partners, so its plan's employer contributions "
        "have a deduction limit of their own, and its section 415 limits join "
        "those of the person's own plans only when the businesses count as "
        "one employer under section 414. For common control, the person must "
        "own at least 80 percent of the partnership's profits or capital "
        "interest. The model pools the limits by default. When "
        "self_employed_partnership_has_separate_pension_limits is true, "
        "the partnership and the person's own businesses have separate "
        "annual-additions and compensation limits and share the person's "
        "elective deferral and catch-up room. "
        "Defined benefit plans are not modeled, so "
        "contributions to them above this limit are cut."
    )
    definition_period = YEAR
    reference = (
        # Subsections (a)(3)(A)(i)(I) and (iv), (a)(8), (a)(10), (a)(12),
        # (h)(1)(C) and (2), and (n).
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec404.htm",
        # Subsections (a)(2), (c)(1), (c)(3)(B) and (D), and (f)(1)(B): one
        # employer's defined contribution plans count as one plan.
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartB-sec415.htm",
        # Subsection (c), under which businesses under common control are one
        # employer for sections 401 and 415 among others, though not for
        # section 404, and (v)(2)(A) and (v)(3)(A), on catch-up
        # contributions.
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartB-sec414.htm",
        # Paragraphs (b)(2)(i), (c) and (e) Example 4: a sole proprietorship
        # and a partnership form a brother-sister group only when the
        # proprietor owns, directly or by attribution, at least 80 percent of
        # the partnership's profits or capital interest.
        "https://www.ecfr.gov/current/title-26/section-1.414(c)-2",
        # Paragraph (f)(1): Treasury keeps that 80 percent brother-sister test
        # when it applies section 415(h)'s more-than-50-percent test.
        "https://www.ecfr.gov/current/title-26/section-1.415(a)-1",
        # PDF pages 7, 10, 15, 39: the employer and compensation of a
        # self-employed person, the plans one employer maintains counting
        # together, SIMPLE IRA compensation, and the worksheet.
        "https://www.irs.gov/pub/irs-prior/p560--2025.pdf#page=7",
        "https://www.irs.gov/pub/irs-prior/p560--2022.pdf#page=34",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.gross_income.retirement_contributions.limit
        # Step 3: earned income before the plan deduction.
        earned_income = person("self_employed_pension_earned_income", period)
        # Steps 4 and 5: the employer contribution rate, reduced because
        # compensation is net of the contribution. Steps 6 and 7 cap the
        # employer contribution at the plan rate times the section
        # 401(a)(17) compensation limit. At current law that never binds the
        # result, because 25% of the compensation limit is 1.25 times the
        # step 8 dollar limit, so the model leaves it out; a reform that set
        # the rate times that limit below the dollar limit would need it.
        rate = p.profit_sharing_deduction_rate
        regular, catch_up, roth = pension_deferral_rooms(person, period)
        additions = p.annual_additions
        employer_limit = earned_income * rate / (1 + rate)
        # Steps 10 to 15: employer contributions stay within step 7 and
        # within half of what is left of earned income after the regular
        # deferrals (step 12), because compensation also excludes the
        # employer contribution. With the regular deferrals, they stay
        # within the dollar limit (step 8).
        annual_additions = min_(
            min_(additions, employer_limit + regular),
            (earned_income + regular) / 2,
        )
        # Steps 16–21: apply compensation and additions limits to gross
        # contributions before excluding designated Roth deferrals once.
        pooled = max_(0, min_(earned_income, annual_additions + catch_up) - roth)

        plan = person("self_employed_pension_plan_business", period)
        separate = person(
            "self_employed_partnership_has_separate_pension_limits", period
        ) & (plan == plan.possible_values.ALL)
        if not np.any(separate):
            return pooled

        # The deductible SE tax is split in proportion to positive plan
        # profits, so each employer has the same share of worksheet step 3.
        partnership_profit = max_(
            0, person("partnership_self_employment_net_earnings", period)
        )
        total_profit = (
            partnership_profit
            + max_(0, person("total_self_employment_income", period))
            + max_(0, person("farm_operations_income", period))
        )
        partnership_share = np.divide(
            partnership_profit,
            total_profit,
            out=np.zeros_like(total_profit),
            where=total_profit > 0,
        )
        partnership = earned_income * partnership_share
        own = earned_income - partnership
        reduced_rate = rate / (1 + rate)
        own_base, own_fast, own_cap = pension_annual_additions_bounds(
            own, reduced_rate, additions
        )
        partner_base, partner_fast, partner_cap = pension_annual_additions_bounds(
            partnership, reduced_rate, additions
        )
        base = own_base + partner_base
        fast = own_fast + partner_fast
        # Spend the regular deferral room on dollar-for-dollar increases
        # first, then on increases of half a dollar per dollar deferred.
        regular_total = min_(
            min_(base + regular, (base + fast + regular) / 2),
            own_cap + partner_cap,
        )
        separate_limit = max_(0, min_(earned_income, regular_total + catch_up) - roth)
        return where(separate, separate_limit, pooled)


def pension_annual_additions_bounds(earned_income, reduced_rate, dollar_limit):
    """Worksheet step 15 at zero deferrals, at the slope change, and at the cap.

    Step 15 is bounded by employer room plus deferrals, half of earned
    income plus deferrals, and the annual-additions dollar limit.
    """
    employer_room = earned_income * reduced_rate
    cap = min_(dollar_limit, earned_income)
    base = min_(cap, min_(employer_room, earned_income / 2))
    fast = min_(cap, max_(base, earned_income - employer_room))
    return base, fast, cap


def pension_deferral_rooms(person, period):
    """Gross regular and catch-up room, and the Roth amount included in them."""
    # Step 9: elective deferrals, up to the section 402(g) room left
    # after deferrals to other employers' plans, which use the regular
    # limit before the catch-up amount.
    other_401k = person("traditional_401k_contributions", period) + person(
        "roth_401k_contributions", period
    )
    traditional_403b = person("traditional_403b_contributions", period)
    roth_403b = person("roth_403b_contributions", period)
    other_403b = traditional_403b + roth_403b
    other_deferrals = other_401k + other_403b
    catch_up_limit = person("k401_catch_up_limit", period)
    elective_deferral_limit = person("elective_deferral_limit", period)
    regular_limit = elective_deferral_limit - catch_up_limit
    # The 403(b) long-service increase applies before the age catch-up.
    # Deferrals that were entered directly count as made.
    allowance = where(
        reaches_regular_limit(traditional_403b, roth_403b, regular_limit),
        max_(person("k403b_long_service_catch_up_allowance", period), 0),
        person("k403b_usable_long_service_catch_up_allowance", period),
    )
    long_service_deferrals = min_(
        min_(allowance, other_403b),
        max_(other_deferrals - regular_limit, 0),
    )
    deferral_room = max_(
        0, elective_deferral_limit - (other_deferrals - long_service_deferrals)
    )
    catch_up_room = min_(deferral_room, catch_up_limit)
    regular_deferral_room = deferral_room - catch_up_room
    reported = person("self_employed_pension_elective_deferrals", period)
    required = person("self_employed_pension_roth_catch_up_required", period)
    # Without a split, assume only deferrals that could be deducted.
    available = regular_deferral_room + where(required, 0, catch_up_room)
    gross = where(reported == -1, available, min_(max_(reported, 0), deferral_room))
    regular = min_(gross, regular_deferral_room)
    catch_up = gross - regular
    # Required Roth catch-ups are part of the reported Roth amount.
    reported_roth = person("self_employed_pension_roth_elective_deferrals", period)
    roth = min_(gross, max_(0, min_(reported, reported_roth)))
    return regular, catch_up, max_(roth, where(required, catch_up, 0))
