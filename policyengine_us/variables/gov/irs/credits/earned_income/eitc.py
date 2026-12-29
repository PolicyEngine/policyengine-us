from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import temporary_override_branch
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_phased_in import (
    phase_in,
)
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    amount_in_whole_cents,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    tax_unit_parent_indices,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_income_test,
)


def co_parent_below_limit(person, period, parameters):
    # irs_gross_income zeros out the inferred dependent's own wages.
    # Use the dependent's positive sources, recovering cents before adding.
    irs = parameters(period).gov.irs
    gross = np.zeros(person.count, dtype=np.float64)
    for source in irs.gross_income.sources:
        components = DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES.get(source, [source])
        for component in components:
            gross += max_(
                0, amount_in_whole_cents(person, period, parameters, component)
            )
    if "capital_gains" in irs.gross_income.sources:
        long = amount_in_whole_cents(
            person, period, parameters, "long_term_capital_gains"
        )
        short = amount_in_whole_cents(
            person, period, parameters, "short_term_capital_gains"
        )
        net = amount_in_whole_cents(person, period, parameters, "capital_gains")
        gross += max_(net, max_(0, long) + max_(0, short))
    if "taxable_social_security" in irs.gross_income.sources:
        gross += amount_in_whole_cents(
            person, period, parameters, "dependent_taxable_social_security"
        )
    return meets_qualifying_relative_income_test(
        person, period, gross, irs.income.exemption.amount
    )


def election_earnings(tax_unit, period, election_year, parameters):
    # Start with return-year roles. An inferred spouse may be a relative.
    identified = np.zeros(tax_unit.count, dtype=bool)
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
            below = meets_qualifying_relative_income_test(
                person,
                period,
                person("irs_gross_income", period),
                parameters(period).gov.irs.income.exemption.amount,
            )
            # IRC 152(c)(3)(B): a disabled sibling can be a qualifying
            # child at any age, without the qualifying-relative income cap.
            disabled = person("is_permanently_and_totally_disabled", period)
            higher = where(below[head], spouse, head)
            related = parent_pair | (siblings & ~disabled[higher])
            identified[inferred] = related & (below[head] ^ below[spouse])

            # A child may identify a co-parent outside the inferred pair.
            # Keep the original roles if that adult cannot be a supported
            # partner. The links alone do not establish a marriage.
            in_pair = np.zeros(person.count, dtype=bool)
            in_pair[head] = in_pair[spouse] = True
            adult = ~person("is_child", period)
            co_parent = np.zeros(person.count, dtype=bool)
            for first, second in (parents, parents[::-1]):
                other = (
                    (first >= 0)
                    & (second >= 0)
                    & in_pair[first]
                    & ~in_pair[second]
                    & adult[second]
                )
                co_parent[second[other]] = True
            if co_parent.any():
                below_other = co_parent_below_limit(person, period, parameters)
                identified &= ~tax_unit.any(co_parent & ~below_other)
            relative = where(below[head], head, spouse)
            dependent = dependent.copy()
            dependent[relative[identified[inferred]]] = True
    if (dependent == tax_unit.members("is_tax_unit_dependent", election_year)).all():
        return tax_unit("eitc_earned_income", election_year), identified
    with temporary_override_branch(
        tax_unit.simulation,
        "eitc_election",
        election_year,
        {"is_tax_unit_dependent": dependent},
    ) as branch:
        return branch.calculate("eitc_earned_income", election_year), identified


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
            prior, identified = election_earnings(
                tax_unit, period, election_year, parameters
            )
            start = tax_unit("eitc_phase_out_start", period)
            agi = tax_unit("adjusted_gross_income", period)
            rate = tax_unit("eitc_phase_out_rate", period)
            reduction = rate * max_(0, max_(prior, agi) - start)
            if identified.any():
                children = tax_unit("eitc_child_count", period)
                single = parameters(period).gov.irs.credits.eitc.phase_out.start
                income = max_(prior[identified], agi[identified])
                excess = np.round(income.astype(np.float64), 2) - single.calc(
                    children[identified]
                )
                reduction[identified] = rate[identified] * max_(0, excess)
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
