from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement.self_employed_pension_contribution_limit import (
    pension_annual_additions_bounds,
    pension_deferral_rooms,
)


class self_employed_health_insurance_earned_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Self-employed health insurance deduction earned income limit"
    unit = USD
    documentation = (
        "Earned income, within the meaning of 26 U.S.C. 401(c), from the "
        "business under which the health plan is established; the "
        "self-employed health insurance deduction cannot exceed it (Form "
        "7206 line 13). The plan may be established under a Schedule C "
        "business, a Schedule F farm, a partnership that reports net earnings "
        "on Schedule K-1 box 14 code A, or an S corporation in which the "
        "person is a more-than-2% shareholder, and earned income from other "
        "businesses does not count. For each of the first three, earned income "
        "is net profit less the part of the deductible part of "
        "self-employment tax attributable to that business (lines 4 to 8) and "
        "less the self-employed SEP, SIMPLE and qualified plan deduction "
        "attributable to it (lines 9 and 10). With the retirement plan under "
        "one named kind (self_employed_pension_plan_business), only "
        "businesses of that kind carry the plan deduction. By default "
        "each business with a net profit has a retirement plan, and the person "
        "chooses how much to contribute to each. Form 7206 has no rule for that "
        "split, so the model takes the split that leaves the most earned income "
        "for the health insurance deduction: the plans under the other "
        "businesses carry as much of the plan deduction as they can. Each plan "
        "can carry up to its own business's earned income. Elective deferrals "
        "can sit in any of the plans, within the person's one section 402(g) "
        "limit and catch-up amount. Employer contributions stay within each "
        "employer's deduction limit, the reduced plan rate (20% at the 25% "
        "rate) times the earned income of the businesses whose plans that "
        "employer maintains. The person is the employer for their own Schedule "
        "C business and farm, whose plans share one limit, and a partnership is "
        "the employer of its partners, so its plan has a limit of its own. The "
        "model figures that limit from the person's own earned income from the "
        "partnership, as in the Pub. 560 worksheet, leaving out other "
        "participants' compensation. The model pools the section 415 dollar "
        "and compensation limits by default. When the partnership and the "
        "person's own businesses are separate employers with separate plans, "
        "set self_employed_partnership_has_separate_pension_limits to use "
        "the partnership's own limits in the line 9 calculation. Each kind "
        "of business is one total per person: all "
        "Schedule C income (SSTB and non-SSTB), all Schedule F profit, all "
        "K-1 box 14 code A earnings and all more-than-2% shareholder wages, "
        "so a loss in one business of a kind reduces line 4. Use "
        "self_employed_health_insurance_plan_business_share to specify "
        "the fraction of that total earned by the plan business. Schedule 1 line "
        "15 is read per person: each person's own deductible self-employment "
        "tax. For an S corporation it is the shareholder's wages from the "
        "corporation (line 11). self_employed_health_insurance_plan_business "
        "names the business; when it is not supplied, the limit uses the "
        "business with the largest earned income, the most that one plan can "
        "deduct. Conservation Reserve Program payments, the optional methods "
        "of figuring net earnings and the personal-services test of section "
        "401(c)(2)(A)(i) are not modeled, so each business's net profit enters "
        "lines 4 and 5 in full. Self-employment income inputs are already net "
        "of any section 911 exclusion (line 12)."
    )
    definition_period = YEAR
    reference = (
        # Subsection (l)(2)(A), and (l)(5) for S corporation shareholders.
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapB-partVI-sec162.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec401.htm",
        # Subsections (a)(3)(A)(i)(I) and (iv), (a)(8), (a)(12), (h)(2) and
        # (n): the 25% limit on an employer's contributions, with one
        # employer's profit-sharing trusts as one trust and a SEP's deduction
        # counted against it; the employer of a self-employed person (the
        # person treated as such under 401(c)(4)) and their compensation,
        # earned income from the plan's business; each plan's contributions
        # within that earned income; and elective deferrals outside the
        # limit.
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec404.htm",
        # Subsection (f)(1)(B): one employer's defined contribution plans
        # count as one plan.
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartB-sec415.htm",
        # Subsection (c): businesses under common control are one employer
        # for section 415, though not for section 404.
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartB-sec414.htm",
        # Paragraphs (b)(2)(i), (c) and (e) Example 4: a sole proprietorship
        # and a partnership form a brother-sister group only when the
        # proprietor owns, directly or by attribution, at least 80 percent of
        # the partnership's profits or capital interest.
        "https://www.ecfr.gov/current/title-26/section-1.414(c)-2",
        # Paragraph (f)(1): Treasury keeps that 80 percent brother-sister test
        # when it applies section 415(h)'s more-than-50-percent test.
        "https://www.ecfr.gov/current/title-26/section-1.415(a)-1",
        # Subsection (g)(1)(A): one elective deferral limit for each
        # individual.
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec402.htm",
        # PDF pages 7, 10: a sole proprietor is their own employer and a
        # partnership is each partner's, and the plans one employer maintains
        # count together.
        "https://www.irs.gov/pub/irs-prior/p560--2025.pdf#page=7",
        "https://www.irs.gov/pub/irs-prior/f7206--2023.pdf#page=1",
        # Where a plan may be established, and one Form 7206 per plan.
        # PDF pages 1-2
        "https://www.irs.gov/pub/irs-prior/i7206--2023.pdf#page=1",
        # The worksheet Form 7206 replaced, used before 2023.
        "https://www.irs.gov/pub/irs-prior/p535--2022.pdf#page=23",
        # The single-business worksheet in the Form 1040 instructions.
        "https://www.irs.gov/pub/irs-prior/i1040gi--2022.pdf#page=89",
    )

    def formula(person, period, parameters):
        return form_7206_line_13(person, period, parameters)


def form_7206_line_7(person, period, line_4, other_line_5_profits=0):
    """Form 7206 line 7 for a business whose line 4 profit is line_4.

    The part of the deductible part of self-employment tax (Schedule 1 line
    15) attributable to the business. The self-employed retirement plan
    limit uses the same split for its earned income (Pub. 560 step 2).
    other_line_5_profits adds the profits of businesses that cannot
    establish the plan but whose self-employment tax is in Schedule 1 line
    15, such as the owners' draw reform's draw profits.
    """
    # Line 5: net profits of every business whose earnings are subject to
    # self-employment tax, leaving out net losses.
    line_5 = (
        max_(0, person("total_self_employment_income", period))
        + max_(0, person("farm_operations_income", period))
        + max_(0, person("partnership_self_employment_net_earnings", period))
        + other_line_5_profits
    )
    # Line 6: the business's share of line 5.
    line_6 = np.divide(
        line_4,
        line_5,
        out=np.zeros_like(line_5),
        where=line_5 > 0,
    )
    # Line 7: that share of Schedule 1 line 15.
    return person("self_employment_tax_ald_person", period) * line_6


def plan_deduction_attributable_to_business(
    plan_deduction, other_earned_income, other_employer_room, deferral_room
):
    """Least part of the plan deduction that one business's plan must carry.

    Every business with a net profit has a retirement plan, and the person
    chooses how much to contribute to each. The plans under the other
    businesses have other_earned_income in all, and each plan's
    contributions stay within its own business's earned income before the
    plan deduction (404(a)(8)(C)).

    Elective deferrals sit outside an employer's deduction limit (404(n)),
    so the person can put them in any plan, within their one section 402(g)
    limit (402(g)(1)(A)) and catch-up amount (414(v)): deferral_room.
    Employer contributions stay within each employer's limit of 25% of
    compensation (404(a)(3)(A)(i)(I)), which for a self-employed person is
    earned income from the business whose plan it is, net of the employer
    contribution (404(a)(8)(D), 404(a)(12)): the reduced rate times earned
    income before the plan deduction (Pub. 560 steps 4 and 5). A sole
    proprietor is the employer for all of their own businesses (401(c)(4),
    404(a)(8)(A)), and their profit-sharing trusts count as one trust for
    that limit (404(a)(3)(A)(iv)); a partnership is the employer of its
    partners, so its plan has a limit of its own. other_employer_room is what
    those limits leave for the other plans' employer contributions when this
    business's plan makes none. The model applies the dollar limit and the
    limit of half of earned income less deferrals to all of the plans
    together, as section 415 requires for one employer's plans
    (415(f)(1)(B)), including a partnership's plan when the person owns at
    least 80 percent of its profits or capital interest (414(c) and Treas.
    Reg. 1.414(c)-2(c)), and the plan deduction is within them.

    So the other plans can carry their employer room plus the person's
    deferral room, up to their earned income, and this business's plan
    carries the rest (Form 7206 line 9). Where that capacity passes the plan
    deduction, this plan carries none of it.
    """
    other_plans = min_(other_earned_income, other_employer_room + deferral_room)
    return max_(0, plan_deduction - other_plans)


def separate_plan_deduction_attributable_to_business(
    deduction,
    same_employer_income,
    employer_income,
    other_employer_income,
    reduced_rate,
    dollar_limit,
    regular,
    catch_up,
):
    """Least deduction the health business must carry with separate limits.

    If its section 415 group can carry at most X (including the health
    business), cap each of that group's regular contribution bounds at X.
    The combined regular capacity is the minimum of the two groups' bases
    plus regular deferrals, half the sum of their bases, slope changes and
    regular deferrals, and their combined dollar caps. Solving those bounds,
    plus the earned income cap, for X gives the minimum required group total.
    The other business in the same group can carry up to its own earned income.
    """
    base, _, _ = pension_annual_additions_bounds(
        employer_income, reduced_rate, dollar_limit
    )
    other_base, other_fast, other_cap = pension_annual_additions_bounds(
        other_employer_income, reduced_rate, dollar_limit
    )
    regular_needed = deduction - catch_up
    half_rate_bound = 2 * regular_needed - regular - other_base - other_fast
    minimum_group_total = np.maximum.reduce(
        [
            deduction - other_employer_income,
            regular_needed - other_base - regular,
            half_rate_bound / 2,
            half_rate_bound - base,
            regular_needed - other_cap,
        ]
    )
    return max_(0, minimum_group_total - same_employer_income)


def form_7206_earned_incomes(person, period, parameters, other_line_5_profits=0):
    """Form 7206 earned income for each possible plan business.

    other_line_5_profits adds the profits of businesses that cannot
    establish the plan here but whose self-employment tax is in Schedule 1
    line 15, such as the owners' draw reform's draw profits.
    """
    # Line 4 for each business that can establish a plan: its net profit,
    # or a partner's net earnings from self-employment.
    schedule_c_profit = max_(0, person("total_self_employment_income", period))
    farm_profit = max_(0, person("farm_operations_income", period))
    partnership_profit = max_(
        0, person("partnership_self_employment_net_earnings", period)
    )

    # Lines 5 to 7: each business takes the deductible part of
    # self-employment tax (Schedule 1 line 15) in proportion to its share
    # of the net profits of every business subject to self-employment tax.
    def attributable_self_employment_tax_deduction(profit):
        return form_7206_line_7(person, period, profit, other_line_5_profits)

    # Line 8 for each self-employment business.
    schedule_c_line_8 = schedule_c_profit - attributable_self_employment_tax_deduction(
        schedule_c_profit
    )
    farm_line_8 = farm_profit - attributable_self_employment_tax_deduction(farm_profit)
    partnership_line_8 = partnership_profit - (
        attributable_self_employment_tax_deduction(partnership_profit)
    )
    # Line 9: the SEP, SIMPLE and qualified plan deduction (Schedule 1 line
    # 16) attributable to each business.
    retirement_plan_deduction = person(
        "self_employed_pension_contribution_ald_person", period
    )
    retirement_plan_business = person("self_employed_pension_plan_business", period)
    retirement_plan_businesses = retirement_plan_business.possible_values
    # With plans under every business with a net profit, their line 8
    # amounts are their earned income (Pub. 560 Deduction Worksheet step 3).
    # Each employer's limit on employer contributions: the reduced plan rate
    # (steps 4 and 5) times the earned income of the businesses whose plans
    # it maintains. The person is the employer for their own Schedule C
    # business and farm, and a partnership for its partners.
    p = parameters(period).gov.irs.gross_income.retirement_contributions.limit
    rate = p.profit_sharing_deduction_rate
    reduced_rate = rate / (1 + rate)
    own_line_8 = schedule_c_line_8 + farm_line_8
    own_businesses_employer_room = reduced_rate * own_line_8
    partnership_employer_room = reduced_rate * partnership_line_8
    # Only deductible deferrals can carry line 9. Use regular room first
    # so any required Roth catch-up is excluded exactly once.
    regular, catch_up, roth = pension_deferral_rooms(person, period)
    deferral_room = regular + catch_up - roth
    regular = min_(regular, deferral_room)
    catch_up = deferral_room - regular

    separate = person(
        "self_employed_partnership_has_separate_pension_limits", period
    ) & (retirement_plan_business == retirement_plan_businesses.ALL)

    def line_9(
        other_businesses_line_8,
        other_businesses_employer_room,
        business,
        same_employer_income,
    ):
        # A retirement plan under one named business: all of line 16.
        named = where(
            retirement_plan_business == business, retirement_plan_deduction, 0
        )
        # Plans under every business with a net profit: the least that this
        # business's plan must carry.
        least = plan_deduction_attributable_to_business(
            retirement_plan_deduction,
            other_businesses_line_8,
            other_businesses_employer_room,
            deferral_room,
        )
        if np.any(separate):
            under_partnership = business == retirement_plan_businesses.PARTNERSHIP
            employer_income = partnership_line_8 if under_partnership else own_line_8
            other_employer_income = (
                own_line_8 if under_partnership else partnership_line_8
            )
            separate_least = separate_plan_deduction_attributable_to_business(
                retirement_plan_deduction,
                same_employer_income,
                employer_income,
                other_employer_income,
                reduced_rate,
                p.annual_additions,
                regular,
                catch_up,
            )
            least = where(separate, separate_least, least)
        return where(
            retirement_plan_business == retirement_plan_businesses.ALL, least, named
        )

    # Line 10 for each self-employment business. The plan under the person's
    # other business can take all of their employer room, up to that
    # business's earned income, when this business's plan makes no employer
    # contribution.
    schedule_c = max_(
        0,
        schedule_c_line_8
        - line_9(
            farm_line_8 + partnership_line_8,
            min_(farm_line_8, own_businesses_employer_room) + partnership_employer_room,
            retirement_plan_businesses.SCHEDULE_C,
            farm_line_8,
        ),
    )
    farm = max_(
        0,
        farm_line_8
        - line_9(
            schedule_c_line_8 + partnership_line_8,
            min_(schedule_c_line_8, own_businesses_employer_room)
            + partnership_employer_room,
            retirement_plan_businesses.SCHEDULE_F,
            schedule_c_line_8,
        ),
    )
    partnership = max_(
        0,
        partnership_line_8
        - line_9(
            schedule_c_line_8 + farm_line_8,
            own_businesses_employer_room,
            retirement_plan_businesses.PARTNERSHIP,
            0,
        ),
    )
    # Line 11: an S corporation shareholder's wages from the corporation.
    s_corporation = max_(0, person("s_corp_shareholder_medicare_wages", period))
    full = schedule_c, farm, partnership, s_corporation
    # Standalone callers with a fixed set of inputs may predate the share.
    try:
        share = person("self_employed_health_insurance_plan_business_share", period)
    except KeyError as error:
        if error.args != ("self_employed_health_insurance_plan_business_share",):
            raise
        return full
    share = np.clip(share, 0, 1)
    if not np.any(share < 1):
        return full

    # Recompute lines 5-8 in double precision before comparing unnamed
    # plans. Rounding line 8 first can move the whole deduction between
    # businesses for qualified business income.
    profits = np.array(
        [schedule_c_profit, farm_profit, partnership_profit], dtype=np.float64
    )
    total = profits.sum(axis=0) + other_line_5_profits
    fractions = np.divide(profits, total, out=np.zeros_like(profits), where=total > 0)
    tax = person("self_employment_tax_ald_person", period).astype(np.float64)
    c, f, partners = profits - fractions * tax
    own = c + f
    deduction = retirement_plan_deduction.astype(np.float64)

    def partial_limit(business, income, other_own):
        rest = (1 - share) * income
        # Other businesses of this kind can carry line 16 even when
        # retirement plans are restricted to this one kind.
        if business == retirement_plan_businesses.PARTNERSHIP:
            named_room = reduced_rate * rest
            employer, other_employer = partners, own
            other_room = named_room + reduced_rate * own
        else:
            named_room = min_(rest, reduced_rate * income)
            employer, other_employer = own, partners
            other_room = (
                min_(other_own + rest, reduced_rate * own) + reduced_rate * partners
            )

        named = plan_deduction_attributable_to_business(
            deduction, rest, named_room, deferral_room
        )
        same_employer = other_own + rest
        least = plan_deduction_attributable_to_business(
            deduction, same_employer + other_employer, other_room, deferral_room
        )
        if np.any(separate):
            separate_least = separate_plan_deduction_attributable_to_business(
                deduction,
                same_employer,
                employer,
                other_employer,
                reduced_rate,
                p.annual_additions,
                regular,
                catch_up,
            )
            least = where(separate, separate_least, least)
        charge = where(
            retirement_plan_business == retirement_plan_businesses.ALL,
            least,
            where(retirement_plan_business == business, named, 0),
        )
        return max_(0, share * income - charge)

    partial = (
        partial_limit(retirement_plan_businesses.SCHEDULE_C, c, f),
        partial_limit(retirement_plan_businesses.SCHEDULE_F, f, c),
        partial_limit(retirement_plan_businesses.PARTNERSHIP, partners, 0),
        share * s_corporation,
    )
    return tuple(
        where(share < 1, min_(candidate, original), original)
        for candidate, original in zip(partial, full)
    )


def form_7206_plan_index(person, period, earned):
    plan_business = person("self_employed_health_insurance_plan_business", period)
    businesses = plan_business.possible_values
    # Break unspecified ties in form order, so only one plan bears the deduction.
    return select(
        [
            plan_business == businesses.SCHEDULE_C,
            plan_business == businesses.SCHEDULE_F,
            plan_business == businesses.PARTNERSHIP,
            plan_business == businesses.S_CORPORATION,
        ],
        [0, 1, 2, 3],
        default=np.argmax(np.broadcast_arrays(*earned), axis=0),
    )


def form_7206_line_13(person, period, parameters, other_line_5_profits=0):
    earned = form_7206_earned_incomes(person, period, parameters, other_line_5_profits)
    return np.choose(form_7206_plan_index(person, period, earned), earned)
