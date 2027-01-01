from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import temporary_override_branch
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_phased_in import (
    phase_in,
)
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_reduction import (
    phase_out,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    tax_unit_parent_indices,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_income_test,
)


def election_earnings(
    tax_unit, period, election_year, parameters, *, with_single_start=False
):
    # Start with return-year roles. An inferred spouse may be a relative.
    single_start = np.zeros(tax_unit.count, dtype=bool)
    relative_income = np.zeros(tax_unit.count)
    person = tax_unit.members
    dependent = person("is_tax_unit_dependent", period)
    parent_ids = (person("parent_1_id", period), person("parent_2_id", period))
    if (parent_ids[0] != 0).any() or (parent_ids[1] != 0).any():
        # Select rows, since parent IDs can be negative or name absent parents.
        rows = np.arange(person.count)
        head = tax_unit.max(where(person("is_tax_unit_head", period), rows, -1)).astype(
            int
        )
        spouse = tax_unit.max(
            where(person("is_tax_unit_spouse", period), rows, -1)
        ).astype(int)
        inferred = (
            ~tax_unit("tax_unit_roles_supplied", period) & (head >= 0) & (spouse >= 0)
        )
        # Two adults alone on an entered joint return are the couple.
        # Every joint return gets the joint limit (26 U.S.C. 32(b)(2)(B)).
        joint = np.zeros(tax_unit.count, dtype=bool)
        if has_input_for_period(tax_unit.simulation, "filing_status", period):
            status = tax_unit("filing_status", period)
            joint = status == status.possible_values.JOINT
            adults = tax_unit.sum(~person("is_child", period))
            inferred &= ~(joint & (adults == 2))
        head = head[inferred]
        spouse = spouse[inferred]
        parents = tax_unit_parent_indices(person, period)
        parent_pair = np.zeros(head.size, dtype=bool)
        siblings = np.zeros(head.size, dtype=bool)
        for parent in parents:
            parent_pair |= (parent[head] == spouse) | (parent[spouse] == head)
        for first in parent_ids:
            for second in parent_ids:
                siblings |= (first[head] != 0) & (first[head] == second[spouse])

        if (parent_pair | siblings).any():
            # Only the election changes. Either adult could be the filer.
            gross_income = person("irs_gross_income", period)
            below = meets_qualifying_relative_income_test(
                person,
                period,
                parameters,
                gross_income,
                parameters(period).gov.irs.income.exemption.amount,
                includes_care_benefits=True,
            )
            identified = (parent_pair | siblings) & (below[head] ^ below[spouse])
            relative = where(below[head], head, spouse)
            dependent = dependent.copy()
            dependent[relative[identified]] = True
            relative_income[inferred] = where(identified, gross_income[relative], 0)

            # Keep the same earnings even when the links cannot settle
            # filing status. A disabled sibling may be a qualifying child
            # at any age (IRC 152(c)(3)(B)).
            disabled = person("is_permanently_and_totally_disabled", period)
            single_start[inferred] = identified & (
                parent_pair | ~(disabled[head] | disabled[spouse])
            )

            # A co-parent outside the pair or an unlinked adult on the
            # return could be the filer's spouse.
            in_pair = np.zeros(person.count, dtype=bool)
            in_pair[head] = in_pair[spouse] = True
            linked = in_pair.copy()
            for first, second in (parents, parents[::-1]):
                names_pair = (first >= 0) & in_pair[first]
                linked |= names_pair
                other_parent = names_pair & (second >= 0) & ~in_pair[second]
                single_start &= ~tax_unit.any(other_parent)
            for parent_id in parent_ids:
                for adult in (head, spouse):
                    shared = np.zeros(tax_unit.count, dtype=parent_id.dtype)
                    shared[inferred] = parent_id[adult]
                    projected = tax_unit.project(shared)
                    for other_id in parent_ids:
                        linked |= (other_id != 0) & (other_id == projected)
            single_start &= ~tax_unit.any(~linked & ~person("is_child", period))
            single_start &= ~joint
    if (dependent == tax_unit.members("is_tax_unit_dependent", election_year)).all():
        earnings = tax_unit("eitc_earned_income", election_year)
    else:
        with temporary_override_branch(
            tax_unit.simulation,
            "eitc_election",
            election_year,
            {"is_tax_unit_dependent": dependent},
        ) as branch:
            earnings = branch.calculate("eitc_earned_income", election_year)
    if with_single_start:
        return earnings, single_start, relative_income
    return earnings


class eitc(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Federal earned income credit"
    reference = "https://uscode.house.gov/us/usc/t26/s32/#a"
    unit = USD
    defined_for = "eitc_eligible"

    def formula(tax_unit, period, parameters):
        takes_up_eitc = tax_unit("takes_up_eitc", period)
        maximum = tax_unit("eitc_maximum", period)
        phased_in = tax_unit("eitc_phased_in", period)
        reduction = tax_unit("eitc_reduction", period)
        limitation = max_(0, maximum - reduction)
        credit = min_(phased_in, limitation)
        election_year = parameters(period).gov.irs.credits.eitc.election_year
        if election_year:
            # TCDTRA section 211 and ARPA section 9626 substitute only
            # earnings. Keep return-year AGI, rates, and eligibility.
            current = tax_unit("eitc_earned_income", period)
            prior, single_start, relative_income = election_earnings(
                tax_unit, period, election_year, parameters, with_single_start=True
            )
            reduction = phase_out(tax_unit, period, prior)
            if single_start.any():
                children = tax_unit("eitc_child_count", period)
                single = parameters(period).gov.irs.credits.eitc.phase_out.start
                # IRC 32(a)(2)(B) counts the taxpayer's income, not the relative's.
                agi = tax_unit("adjusted_gross_income", period).astype(np.float64)
                if has_input_for_period(
                    tax_unit.simulation, "adjusted_gross_income", period
                ):
                    gross = tax_unit.members("irs_gross_income", period).astype(
                        np.float64
                    )
                    modeled_agi = tax_unit.sum(gross) - tax_unit(
                        "above_the_line_deductions", period
                    )
                    # An entered total differing from modeled AGI by a dollar
                    # or more already excludes the relative's income.
                    contained = np.abs(agi - modeled_agi) < 1
                    relative_income = where(contained, relative_income, 0)
                agi -= relative_income
                rate = tax_unit("eitc_phase_out_rate", period)
                income = max_(prior[single_start], agi[single_start])
                excess = np.round(income.astype(np.float64), 2) - single.calc(
                    children[single_start]
                )
                reduction[single_start] = rate[single_start] * max_(0, excess)
            alternative = min_(
                phase_in(tax_unit, period, prior),
                max_(0, maximum - reduction),
            )
            credit = where(prior > current, max_(credit, alternative), credit)
        # EITC is claimed on a filed federal return (26 USC § 32, Form
        # 1040 with Schedule EIC). Non-filers receive $0. We cannot use
        # `tax_unit_is_filer` directly because it depends on
        # `eligible_for_refundable_credits`, which reads `eitc` — a
        # circular reference. Instead, compose the filer condition from
        # its non-circular inputs.
        is_required = tax_unit("tax_unit_is_required_to_file", period)
        files_voluntarily = tax_unit("would_file_taxes_voluntarily", period)
        would_file_for_credits = tax_unit(
            "would_file_if_eligible_for_refundable_credit", period
        )
        is_filer = is_required | files_voluntarily | would_file_for_credits
        return credit * takes_up_eitc * is_filer
