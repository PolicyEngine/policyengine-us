from policyengine_us.model_api import *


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
        "attributable to it (lines 9 and 10); the model bases that plan "
        "deduction on Schedule C income, so only the Schedule C business "
        "subtracts it. Each kind of business is one total per person: all "
        "Schedule C income (SSTB and non-SSTB), all Schedule F profit, all "
        "K-1 box 14 code A earnings and all more-than-2% shareholder wages, "
        "so a loss in one business of a kind reduces line 4. "
        "self_employed_health_insurance_plan_business_profit replaces that "
        "total with the plan business's own net profit. Its line 5 then leaves "
        "out any loss in the kind's other businesses, and its line 9 is the "
        "part of the retirement plan deduction that the other Schedule C "
        "businesses' earned income cannot cover. Schedule 1 line "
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
        "https://www.law.cornell.edu/uscode/text/26/162#l",
        "https://www.law.cornell.edu/uscode/text/26/401#c_2_A",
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
        return form_7206_line_13(person, period)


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


def form_7206_earned_incomes(person, period, other_line_5_profits=0):
    """Form 7206 earned income for each possible plan business.

    other_line_5_profits adds the profits of businesses that cannot
    establish the plan here but whose self-employment tax is in Schedule 1
    line 15, such as the owners' draw reform's draw profits.
    """
    # Net profit from each kind of business that can establish a plan, or a
    # partner's net earnings from self-employment.
    schedule_c_profit = max_(0, person("total_self_employment_income", period))
    farm_profit = max_(0, person("farm_operations_income", period))
    partnership_profit = max_(
        0, person("partnership_self_employment_net_earnings", period)
    )
    plan_business = person("self_employed_health_insurance_plan_business", period)
    businesses = plan_business.possible_values
    plan_business_profit = person(
        "self_employed_health_insurance_plan_business_profit", period
    )

    # Line 4: the named business's own net profit when supplied, and otherwise
    # all net profit of its kind.
    def line_4(kind_profit, business):
        supplied = (plan_business == business) & (plan_business_profit >= 0)
        return where(supplied, plan_business_profit, kind_profit)

    # Lines 5 to 8: each business takes the deductible part of
    # self-employment tax (Schedule 1 line 15) in proportion to its share
    # of the net profits of every business subject to self-employment tax.
    def line_8(profit, kind_profit):
        # A profit above its kind's total means that the kind's other
        # businesses had a net loss, which line 5 leaves out.
        netted_loss = max_(0, profit - kind_profit)
        return profit - form_7206_line_7(
            person, period, profit, other_line_5_profits + netted_loss
        )

    schedule_c_line_4 = line_4(schedule_c_profit, businesses.SCHEDULE_C)
    # Line 9: the SEP, SIMPLE and qualified plan deduction (Schedule 1 line
    # 16) is attributable to the Schedule C businesses. Each one's plan
    # deducts no more than its own earned income (26 U.S.C. 404(a)(8)(C)) and
    # the person sets the contributions to each, so the health plan's business
    # carries only what the others' earned income cannot cover.
    other_schedule_c_profit = max_(0, schedule_c_profit - schedule_c_line_4)
    schedule_c_line_9 = max_(
        0,
        person("self_employed_pension_contribution_ald_person", period)
        - line_8(other_schedule_c_profit, schedule_c_profit),
    )
    # Line 10 for each self-employment business.
    schedule_c = max_(
        0, line_8(schedule_c_line_4, schedule_c_profit) - schedule_c_line_9
    )
    farm = max_(0, line_8(line_4(farm_profit, businesses.SCHEDULE_F), farm_profit))
    partnership = max_(
        0,
        line_8(line_4(partnership_profit, businesses.PARTNERSHIP), partnership_profit),
    )
    # Line 11: an S corporation shareholder's wages from the corporation.
    s_corporation = max_(0, person("s_corp_shareholder_medicare_wages", period))
    return schedule_c, farm, partnership, s_corporation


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


def form_7206_line_13(person, period, other_line_5_profits=0):
    earned = form_7206_earned_incomes(person, period, other_line_5_profits)
    return np.choose(form_7206_plan_index(person, period, earned), earned)
