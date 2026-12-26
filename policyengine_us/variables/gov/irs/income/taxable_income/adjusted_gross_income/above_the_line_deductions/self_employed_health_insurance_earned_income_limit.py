from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement.self_employed_pension_contribution_limit import (
    elective_deferral_room,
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
        "attributable to it (lines 9 and 10); the model bases that plan "
        "deduction on Schedule C income, so only the Schedule C business "
        "subtracts it. Each kind of business is one total per person: all "
        "Schedule C income (SSTB and non-SSTB), all Schedule F profit, all "
        "K-1 box 14 code A earnings and all more-than-2% shareholder wages, "
        "so a loss in one business of a kind reduces line 4. "
        "self_employed_health_insurance_plan_business_share takes the plan "
        "business's part of that total when the person has several businesses "
        "of the kind. The retirement plan deduction then goes to the person's "
        "other Schedule C businesses first, up to what their plans can deduct, "
        "and line 9 takes the rest. Schedule 1 line "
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
        # Subsections (a)(3)(A)(i)(I), (a)(8)(C) and (D) and (n): what each
        # business's retirement plan can deduct.
        "https://uscode.house.gov/us/usc/t26/s404/#a",
        # Each business is a separate employer under sections 401 to 404.
        "https://www.ecfr.gov/current/title-26/section-1.401-10#p-1.401-10(b)(2)",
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


def form_7206_earned_incomes(person, period, parameters, other_line_5_profits=0):
    """Form 7206 earned income for each possible plan business.

    other_line_5_profits adds the profits of businesses that cannot
    establish the plan here but whose self-employment tax is in Schedule 1
    line 15, such as the owners' draw reform's draw profits.
    """
    # The plan business's part of its kind's total.
    share = np.clip(
        person("self_employed_health_insurance_plan_business_share", period), 0, 1
    )
    # Line 4 for each business that can establish a plan: its net profit,
    # or a partner's net earnings from self-employment.
    schedule_c_profit = max_(0, person("total_self_employment_income", period))
    farm_profit = max_(0, person("farm_operations_income", period))
    partnership_profit = max_(
        0, person("partnership_self_employment_net_earnings", period)
    )

    # Lines 5 to 8: each business takes the deductible part of
    # self-employment tax (Schedule 1 line 15) in proportion to its share
    # of the net profits of every business subject to self-employment tax.
    def line_8(profit):
        return profit - form_7206_line_7(person, period, profit, other_line_5_profits)

    # Line 9: the SEP, SIMPLE and qualified plan deduction (Schedule 1 line
    # 16) is attributable to the Schedule C business.
    retirement_plan_deduction = person(
        "self_employed_pension_contribution_ald_person", period
    )
    line_9 = where(
        share < 1,
        least_plan_deduction(
            person,
            period,
            parameters,
            retirement_plan_deduction,
            line_8((1 - share) * schedule_c_profit),
        ),
        retirement_plan_deduction,
    )
    # Line 10 for each self-employment business.
    schedule_c = max_(0, line_8(share * schedule_c_profit) - line_9)
    farm = max_(0, line_8(share * farm_profit))
    partnership = max_(0, line_8(share * partnership_profit))
    # Line 11: an S corporation shareholder's wages from the corporation.
    s_corporation = share * max_(0, person("s_corp_shareholder_medicare_wages", period))
    return schedule_c, farm, partnership, s_corporation


def least_plan_deduction(
    person, period, parameters, plan_deduction, other_earned_income
):
    """The least retirement plan deduction the health plan's business carries.

    The person chooses what to contribute under each Schedule C business, and
    putting it under the others leaves the most earned income here. Each
    business is a separate employer (26 CFR 1.401-10(b)(2)). So the others'
    plans can deduct employer contributions up to the plan rate on their own
    earned income (26 U.S.C. 404(a)(3)(A)(i)(I) and (a)(8)(D)), reduced because
    that income is net of the contribution, plus the person's elective
    deferrals (404(n)), and no more than that earned income (404(a)(8)(C)).
    """
    p = parameters(period).gov.irs.gross_income.retirement_contributions.limit
    rate = p.profit_sharing_deduction_rate
    employer_room = other_earned_income * rate / (1 + rate)
    other_plans = min_(
        other_earned_income, employer_room + elective_deferral_room(person, period)
    )
    return max_(0, plan_deduction - other_plans)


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
