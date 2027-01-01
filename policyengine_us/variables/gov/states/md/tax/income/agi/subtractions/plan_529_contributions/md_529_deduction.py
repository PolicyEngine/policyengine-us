from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    own_gross_income,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_income_test,
)
from policyengine_us.variables.household.demographic.tax_unit._head_or_spouse_candidates import (
    head_or_spouse_candidates,
)
from policyengine_us.variables.gov.states.md.tax.income.agi.subtractions.plan_529_contributions._contributions import (
    cents,
    contributor,
    matches_breakdown,
)


class md_529_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maryland 529 plan contribution subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-208",
        "https://mgaleg.maryland.gov/2016RS/Chapters_noln/CH_197_sb0374t.pdf#page=2",
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=17",
    )
    defined_for = StateCode.MD

    def formula_2015(tax_unit, period, parameters):
        # Keep the prior estimate for the year before Chapter 197 applies.
        p = parameters(
            period
        ).gov.states.md.tax.income.agi.subtractions.plan_529_contributions
        contributions = tax_unit("investment_in_529_plan", period)
        beneficiaries = add(tax_unit, period, ["count_529_contribution_beneficiaries"])
        filing_status = tax_unit("filing_status", period)
        return min_(contributions, p.cap[filing_status] * max_(beneficiaries, 1))

    def formula_2016(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.md.tax.income.agi.subtractions.plan_529_contributions
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        members = tax_unit.members
        contributions = members("investment_in_529_plan_indv", period)
        amounts = cents(contributions)
        counts = members("count_529_contribution_beneficiaries", period)
        from_head = cents(members("md_529_contribution_from_head", period))
        from_spouse = cents(members("md_529_contribution_from_spouse", period))

        # Somebody alone on a return is its filer. Without entered roles, the
        # model can take a filer's older parent for the head. One person files
        # a return that isn't joint, so the second adult's contribution counts
        # there if the head has none.
        first = members("is_tax_unit_head", period) | tax_unit.project(
            tax_unit.nb_persons() == 1
        )
        second = members("is_tax_unit_spouse", period)
        second_files = (
            ~joint
            & (tax_unit.sum(where(first, amounts, 0) + from_head) == 0)
            & (tax_unit.sum(where(second, amounts, 0)) > 0)
        )
        head = where(tax_unit.project(second_files), second, first)
        spouse = second & tax_unit.project(joint)

        # IRC 152(c)(3), (d)(1)(B). When neither adult can be a qualifying
        # child, only the one below the income limit can be a dependent.
        # An entered role or head flag says who files instead.
        role = members("tax_unit_role_input", period)
        roles = role.possible_values
        has_role = tax_unit.any(role != roles.UNSPECIFIED)
        # Roles for everybody name one head and at most one spouse. Roles for
        # some need flags that name one head, and a spouse on a joint return.
        # Any other list stops here.
        all_roles = tax_unit.all(role != roles.UNSPECIFIED)
        one_head = tax_unit.sum(role == roles.HEAD) == 1
        valid = one_head & (tax_unit.sum(role == roles.SPOUSE) <= 1)
        named = (tax_unit.sum(first) == 1) & (
            ~joint | (tax_unit.sum(second & ~first) == 1)
        )
        if (has_role & ~where(all_roles, valid, named)).any():
            tax_unit("tax_unit_roles_supplied", period)
        inferred = ~joint & ~has_role
        if has_input_for_period(members.simulation, "is_tax_unit_head", period):
            inferred = inferred & ~tax_unit.any(first)
        candidates = head_or_spouse_candidates(members, period)
        irs = parameters(period).gov.irs
        ages = irs.dependent.ineligible_age
        age_limit = where(
            members("is_full_time_student", period), ages.student, ages.non_student
        )
        possible_child = (members("age", period) < age_limit) | members(
            "is_permanently_and_totally_disabled", period
        )
        # The filer's parent, or somebody who isn't related to the filer, isn't
        # the filer. Such an entry for one of the two says that the other files.
        not_filer = members("is_parent_of_filer_or_spouse", period) | ~members(
            "is_related_to_head_or_spouse", period
        )
        # An earlier calculation can have stored the other adult as a dependent
        # of the inferred head. Only an entered flag rules somebody out here.
        if not has_input_for_period(
            members.simulation, "is_tax_unit_dependent", period
        ):
            adults = ~members("is_child", period)
            told = (tax_unit.sum(adults) == 2) & (tax_unit.sum(adults & not_filer) == 1)
            candidates = where(tax_unit.project(told), adults, candidates)
        shown = tax_unit.sum(candidates & not_filer) == 1
        check_income = (
            inferred
            & (tax_unit.sum(candidates) == 2)
            & (shown | ~tax_unit.any(candidates & possible_child))
        )
        if check_income.any():
            below = meets_qualifying_relative_income_test(
                members,
                period,
                parameters,
                own_gross_income(members, period, parameters),
                irs.income.exemption.amount,
                includes_care_benefits=True,
            )
            identified = check_income & (tax_unit.sum(candidates & below) == 1)
            use_income = tax_unit.project(identified)
            dependent = where(tax_unit.project(shown), not_filer, below)
            head = where(use_income, candidates & ~dependent, head)
            # A dependent who gave can have a count of their own. Somebody who
            # gave nothing, or who can be a child, can be a beneficiary. That
            # count holds for the filer, as a minor's does. But if it is the
            # only one and the filer lists gifts for as many people, it isn't
            # the filer's number: the rest went to somebody else.
            only_count = counts == tax_unit.project(tax_unit.sum(counts))
            all_listed = counts <= tax_unit.project(tax_unit.sum(from_head > 0))
            own_count = (
                dependent
                & ~possible_child
                & ((amounts > 0) | (only_count & all_listed))
            )
            counts = where(use_income & candidates & own_count, 0, counts)

        # Section 10-208(o)(2)(i) assigns the subtraction to the contributor.
        # Only remove a dependent's contribution from an unexplained total
        # when the filer says the total includes it.
        total = tax_unit("investment_in_529_plan", period)
        inclusive = tax_unit("md_529_total_includes_dependents", period)
        others = tax_unit.sum(where(head | spouse, 0, amounts)).astype(np.int64)
        eligible = max_(0, cents(total) - where(inclusive, others, 0))

        # Adding the stored amounts and then storing the sum can move a
        # computed total by a cent even when each input retains its cents.
        computed = cents(tax_unit.sum(contributions).astype(np.float32))
        matches_sum = cents(total) == computed
        sole_filer_total = where(joint | matches_sum, 0, eligible)

        # Section 10-208(o)(3) limits each contributor's gifts to each
        # beneficiary. Both spouses can fund the same beneficiary.
        return_limit = cents(p.cap[filing_status])
        limit = where(joint, cents(p.cap.SINGLE), return_limit)

        # A couple can enter their number of beneficiaries once, on either
        # spouse. It then holds for both. Counts on dependents are used only
        # if no filer has one.
        filer_count = tax_unit.sum(where(head | spouse, counts, 0)).astype(np.int64)
        all_counts = tax_unit.sum(counts).astype(np.int64)
        shared = where(filer_count > 0, filer_count, all_counts)
        head_total, head_deduction, head_count, head_gifts, head_excess = contributor(
            tax_unit, head, amounts, counts, shared, from_head, limit, sole_filer_total
        )
        spouse_total, spouse_deduction, spouse_count, spouse_gifts, spouse_excess = (
            contributor(tax_unit, spouse, amounts, counts, shared, from_spouse, limit)
        )
        filers = head_total + spouse_total
        deduction = head_deduction + spouse_deduction

        complete = matches_sum | matches_breakdown(
            tax_unit, total, eligible, amounts, filers, others, inclusive
        )

        # With both counts we know the number of contributor-beneficiary
        # pairs even without the amounts. A single count on a pooled joint
        # return is the number of distinct beneficiaries for that return.
        both_entered = tax_unit.any(head & (counts > 0)) & tax_unit.any(
            spouse & (counts > 0)
        )
        single_count = (shared > 0) & ~both_entered
        pairs = where(
            single_count,
            np.maximum(shared, np.maximum(head_count, spouse_count)),
            head_count + spouse_count,
        )
        per_pair = (head_count > 0) & (spouse_count > 0) & ~single_count
        estimate_limit = where(per_pair, limit, return_limit)
        # Section 10-208(o)(4) leaves listed excess for later years.
        consistent = joint & (head_gifts + spouse_gifts <= eligible)
        available = eligible - where(consistent, head_excess + spouse_excess, 0)
        estimate = min_(available, estimate_limit * max_(pairs, 1))

        # With one personal total, the joint balance belongs to the other
        # spouse unless it falls short of that spouse's listed gifts.
        partial = joint & ~complete & (shared == 0) & (head_gifts + spouse_gifts > 0)
        if partial.any():
            head_paid = tax_unit.sum(where(head, amounts, 0)).astype(np.int64)
            spouse_paid = tax_unit.sum(where(spouse, amounts, 0)).astype(np.int64)
            balance = eligible - head_paid - spouse_paid
            missing_head = (head_paid == 0) & (spouse_paid > 0) & tax_unit.any(head)
            missing_spouse = (spouse_paid == 0) & (head_paid > 0) & tax_unit.any(spouse)
            missing_gifts = where(missing_head, head_gifts, spouse_gifts)
            infer = (
                partial
                & (missing_head | missing_spouse)
                & (balance > 0)
                & (balance >= missing_gifts)
            )
            # A spouse with no list shares the return's listed beneficiaries.
            # With a list, contributor counts one more for an unlisted balance.
            listed = tax_unit.sum((from_head > 0) | (from_spouse > 0)).astype(np.int64)
            missing = where(tax_unit.project(missing_head), head, spouse)
            gifts = where(tax_unit.project(missing_head), from_head, from_spouse)
            inferred_amounts = where(missing, tax_unit.project(balance), 0)
            inferred_count = where(missing_gifts == 0, listed, 0)
            _, other_deduction, _, _, _ = contributor(
                tax_unit,
                missing,
                inferred_amounts,
                counts,
                inferred_count,
                gifts,
                limit,
            )
            known_deduction = where(missing_head, spouse_deduction, head_deduction)
            estimate = where(infer, known_deduction + other_deduction, estimate)
        return where(complete, deduction, estimate) / 100
