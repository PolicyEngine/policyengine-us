from policyengine_us.model_api import *


class ut_ctc_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Utah Child Tax Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://le.utah.gov/xcode/Title59/Chapter10/59-10-S1047.html",
        "https://www.law.cornell.edu/uscode/text/26/24#h_4",
        # 2025 TC-40 instructions, Child Tax Credit (code AT).
        "https://files.tax.utah.gov/tax/forms/2025/tc-40inst.pdf#page=24",
    )
    defined_for = StateCode.UT

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ut.tax.income.credits.ctc
        person = tax_unit.members
        # Utah Code 59-10-1047(1)(e) counts a child "with respect to whom the
        # claimant is allowed to claim a tax credit under Section 24". Those
        # words cover the credit for other dependents too, which goes to an
        # unrelated dependent child (IRC 24(h)(4)(A)) and to a child who fails
        # the federal SSN rules, or whose filer does (IRC 24(h)(4)(C)).
        # Section 59-10-1018 has the same words, so both credits share a test.
        # The TC-40 instructions name only the federal child tax credit; this
        # follows the statute, whose words are broader. The second test keeps
        # a federal qualifying child if a reform sets section 24's amounts to 0.
        child = person("ut_qualifying_dependent", period) | (
            person("ctc_qualifying_child_ignoring_filer_identification", period)
            & person.tax_unit("filer_meets_ctc_identification_requirements", period)
        )
        age = person("age", period)
        ut_child_age_eligible = p.child_age_threshold.calc(age)
        eligible_child = child & ut_child_age_eligible
        eligible_children = tax_unit.sum(eligible_child)
        base_amount = p.amount * eligible_children
        # Utah Code 59-10-1047(1)(d): modified adjusted gross income is the
        # claimant's and spouse's adjusted gross income, plus interest income
        # left out of it, plus the additions of Section 59-10-114. Nothing is
        # subtracted: the TC-40 worksheet starts from line 6 (total income),
        # before Utah subtractions and the state tax refund. Its line 4 takes
        # out the TC-40A code 57 addition (other states' municipal bond
        # interest) because line 6 adds all federal tax-exempt interest. The
        # model computes no such addition (ut_additions is the
        # ut_other_additions input alone), so ut_total_income plus
        # tax_exempt_interest_income counts that interest once, unless the
        # code 57 amount is also entered in ut_other_additions.
        relevant_income = tax_unit_non_dep_add(
            tax_unit,
            period,
            ["ut_total_income", "tax_exempt_interest_income"],
        )
        filing_status = tax_unit("filing_status", period)
        reduction_start = p.reduction.start[filing_status]
        excess_income = max_(relevant_income - reduction_start, 0)
        reduction = excess_income * p.reduction.rate
        return max_(base_amount - reduction, 0)
