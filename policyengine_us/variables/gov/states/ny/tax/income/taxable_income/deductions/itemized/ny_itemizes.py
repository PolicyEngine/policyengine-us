from policyengine_us.model_api import *

# The State and City tax the election can move. Tax before refundable
# credits is tax before credits less the non-refundable credits, which tax
# before credits caps.
TAXES_THE_ELECTION_MOVES = [
    "ny_income_tax_before_refundable_credits",
    "nyc_income_tax_before_refundable_credits",
]
# The refundable credits that follow the election.
CREDITS_THE_ELECTION_MOVES = [
    # The tuition credit depends on the deduction and tuition elections.
    "ny_college_tuition_credit",
    # The school tax credit's rate reduction amount is a schedule of City
    # taxable income.
    "nyc_school_tax_credit",
    # The City income tax elimination credit is a share of City tax before
    # refundable credits, less the City EITC and child care credit.
    "nyc_income_tax_elimination_credit",
]
# The New York EITC is reduced by the household credit allowed, which tax
# before credits caps, and the supplemental EITC is a share of the EITC. The
# election moves them only where it moves the household credit allowed.
EITCS_THE_ELECTION_MOVES = ["ny_eitc", "ny_supplemental_eitc"]


def get_ny_itemization_branch(tax_unit, period, itemizes: bool):
    """Calculate the tax under a hypothetical New York election."""
    # Before 2018, federal itemization depends on NYC tax under the proposed
    # election. Apply the hypothetical election before testing federal
    # eligibility. Both branches inherit any supplied deduction amount.
    overrides = {
        "ny_itemized_election_applies": np.full(tax_unit.count, itemizes, dtype=bool)
    }
    return get_override_branch(
        tax_unit.simulation,
        "ny_itemizing" if itemizes else "ny_not_itemizing",
        period,
        overrides,
    )


def restore_ny_itemization_branch(simulation, name: str, branch, previous, sentinel):
    """Release a temporary NY comparison branch while preserving pre-existing entries."""
    if previous is sentinel:
        if branch is None:
            simulation.branches.pop(name, None)
        elif branch is not simulation and simulation.branches.get(name) is branch:
            del simulation.branches[name]
    else:
        simulation.branches[name] = previous


def coordinated_spouse_heads(tax_unit, period, elects):
    person = tax_unit.members
    no_spouses = np.zeros(person.count, dtype=bool)
    filing_status = tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    if not (separate & elects).any():
        return no_spouses

    # Without marital units in a household situation, Core can put
    # unrelated filers in one default unit.
    situation = tax_unit.simulation.situation_input
    if (
        situation is not None
        and not {"marital_unit", "marital_units"} & situation.keys()
    ):
        return no_spouses

    head = person("is_tax_unit_head", period)
    in_ny = person.household("state_code", period) == StateCode.NY
    separate_head = head & in_ny & tax_unit.project(separate)
    marital_unit = person.marital_unit
    # The marital unit represents cohabiting spouses. The default unit
    # can span unrelated households in a batch of returns.
    home = person.household.members_entity_id
    same_home = marital_unit.min(home) == marital_unit.max(home)
    couple = (
        same_home
        & (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(separate_head) == 2)
    )
    linked_heads = separate_head & couple
    if not linked_heads.any():
        return linked_heads

    required = tax_unit("ny_tax_unit_is_required_to_file", period)
    required_heads = linked_heads & tax_unit.project(required)
    return linked_heads & (marital_unit.sum(required_heads) == 2)


def require_matching_spouse_elections(tax_unit, elects, spouse_heads):
    if not spouse_heads.any():
        return elects

    electing_heads = spouse_heads & tax_unit.project(elects)
    marital_unit = tax_unit.members.marital_unit
    split = marital_unit.sum(electing_heads) != 2
    return elects & ~tax_unit.any(spouse_heads & split)


def tax_the_election_moves(branch, period, credits):
    """
    The New York State and City tax in ``branch`` that the election can move:
    tax before refundable credits, less ``credits``.

    It leaves out the credits the election moves only through federal tax,
    such as the Empire State child credit, so the branch does not
    recalculate federal tax.
    """
    tax = sum(branch.calculate(name, period) for name in TAXES_THE_ELECTION_MOVES)
    return tax - sum(branch.calculate(name, period) for name in credits)


class ny_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Itemizes New York deductions"
    documentation = (
        "Whether the tax unit elects to itemize on its New York return. "
        "An uncoordinated return must have itemized deductions exceeding "
        "the standard deduction; linked separate spouses required to file "
        "must both have itemized deductions at least equal to standard, "
        "with at least one strictly exceeding standard. Before 2018, "
        "only federal itemizers may elect. For City residents and filers "
        "with tuition expenses, compare State and City tax under both "
        "elections. On a tie, filers with tuition take the standard "
        "deduction. When both linked spouses must file separate New York "
        "returns, both must elect itemization. Compare their combined tax "
        "when either return needs a tax comparison."
    )
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/613",
        # N.Y. Tax Law 615(a), current text (supports the 2018 rule), and
        # 615(d)(4), where the Legislature allows no college tuition itemized
        # deduction to a filer who claims the college tuition credit.
        "https://legislation.nysenate.gov/pdf/laws/TAX615",
        # L.2018 ch. 59, Part JJ, sections 3 and 7: the Legislature amends
        # 615(a) for taxable years from 2018 (supports both rules).
        "https://legislation.nysenate.gov/pdf/bills/2017/S7509C#page=42",
        # 2017 Form IT-201 instructions, line 34 (supports the 2017 rule).
        "https://www.tax.ny.gov/pdf/2017/inc/it201i_2017.pdf#page=20",
        # 2018 Form IT-196 instructions, New for 2018.
        "https://www.tax.ny.gov/pdf/2018/inc/it196i_2018.pdf#page=1",
        # 2025 Form IT-201 instructions, line 34, whose note gives the choice
        # of a college tuition credit or itemized deduction.
        "https://www.tax.ny.gov/forms/html-instructions/2025/it/it201i-2025.htm#step-5",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.deductions.itemized
        # Values both choices share, calculated before branching so that
        # both branches inherit them rather than recalculate them. Federal
        # itemizing is not among them: the federal deduction for state and
        # local taxes adds New York City income tax, which follows this
        # election, so the federal choice is not calculated here.
        tax_unit("ny_agi", period)
        standard = tax_unit("ny_standard_deduction", period)
        itemized = tax_unit("ny_itemized_deductions", period)
        tuition = tax_unit("ny_allowable_college_tuition_expenses", period)
        simulation = tax_unit.simulation
        sentinel = object()
        previous_itemizing = simulation.branches.get("ny_itemizing", sentinel)
        previous_not_itemizing = simulation.branches.get("ny_not_itemizing", sentinel)
        itemizing = None
        not_itemizing = None
        try:
            if p.federal_itemization_required:
                # Before 2018, N.Y. Tax Law 615(a) lets only a filer who itemized
                # federally elect the New York itemized deduction. The federal
                # choice is the one made when New York itemizes, as it is taken
                # from the branch where New York itemizes.
                itemizing = get_ny_itemization_branch(tax_unit, period, itemizes=True)
                may_itemize = itemizing.calculate("tax_unit_itemizes", period)
                if not may_itemize.any():
                    return may_itemize
            else:
                may_itemize = np.ones(tax_unit.count, dtype=bool)
            exceeds_standard = may_itemize & (itemized > standard)
            spouse_heads = coordinated_spouse_heads(tax_unit, period, exceeds_standard)
            marital_unit = tax_unit.members.marital_unit
            pair_has_below_standard = np.zeros(tax_unit.count, dtype=bool)
            if spouse_heads.any():
                # Under N.Y. Tax Law section 615(b)(1), linked separate filers
                # both required to file may both elect to itemize even when one
                # spouse's itemized deduction is below standard, so compare
                # combined liability whenever at least one spouse exceeds
                # standard and both may itemize.
                pair_has_exceeding = marital_unit.any(
                    spouse_heads & tax_unit.project(exceeds_standard)
                )
                in_coordinated_pair = tax_unit.any(spouse_heads)
                below_standard = itemized < standard
                pair_has_below_standard = tax_unit.any(
                    spouse_heads
                    & marital_unit.any(spouse_heads & tax_unit.project(below_standard))
                )
                candidates = where(
                    in_coordinated_pair,
                    may_itemize & tax_unit.any(spouse_heads & pair_has_exceeding),
                    exceeds_standard,
                )
                candidates = require_matching_spouse_elections(
                    tax_unit, candidates, spouse_heads
                )
            else:
                candidates = exceeds_standard
            in_nyc = tax_unit.any(tax_unit.members.household("in_nyc", period))
            # NYC's refundable school tax credit can shrink with taxable income
            # even when neither choice includes a tuition benefit, and linked
            # MFS pairs with one spouse below standard must compare combined tax.
            compare_tax = candidates & (
                (tuition > 0) | in_nyc | pair_has_below_standard
            )
            if not compare_tax.any():
                return candidates
            if spouse_heads.any():
                comparing_heads = spouse_heads & tax_unit.project(compare_tax)
                compare_tax |= tax_unit.any(
                    spouse_heads & marital_unit.any(comparing_heads)
                )
            itemizing = get_ny_itemization_branch(tax_unit, period, itemizes=True)
            not_itemizing = get_ny_itemization_branch(tax_unit, period, itemizes=False)
            # The election moves New York taxable income, which New York City
            # taxable income adds, and it decides the college tuition credit, so
            # the choices are compared on the State plus City tax they move. The
            # Yonkers resident surcharge is a fixed share of State tax, so it
            # cannot change which choice costs less.
            credits = list(CREDITS_THE_ELECTION_MOVES)
            # Where the household credit allowed is the same under both choices,
            # so is the New York EITC, and leaving it out of both sides spares
            # the branches its federal credit (in 2021, recalculated under the
            # law before the American Rescue Plan Act).
            household_credit_moves = itemizing.calculate(
                "ny_household_credit", period
            ) != not_itemizing.calculate("ny_household_credit", period)
            if (compare_tax & household_credit_moves).any():
                credits += EITCS_THE_ELECTION_MOVES
            tax_if_itemizing = tax_the_election_moves(itemizing, period, credits)
            tax_if_not_itemizing = tax_the_election_moves(
                not_itemizing, period, credits
            )
        finally:
            restore_ny_itemization_branch(
                simulation, "ny_itemizing", itemizing, previous_itemizing, sentinel
            )
            restore_ny_itemization_branch(
                simulation,
                "ny_not_itemizing",
                not_itemizing,
                previous_not_itemizing,
                sentinel,
            )
        # Preserve the larger deduction on a tie without a tuition credit.
        tolerance = 0.01
        savings = tax_if_not_itemizing - tax_if_itemizing
        has_tuition = tuition > 0
        if spouse_heads.any():
            spouse_savings = where(spouse_heads, tax_unit.project(savings), 0)
            pair_savings = marital_unit.sum(spouse_savings)
            savings = where(
                tax_unit.any(spouse_heads),
                tax_unit.sum(where(spouse_heads, pair_savings, 0)),
                savings,
            )
            tuition_heads = spouse_heads & tax_unit.project(has_tuition)
            has_tuition |= tax_unit.any(spouse_heads & marital_unit.any(tuition_heads))
        prefers_itemizing = where(
            has_tuition | pair_has_below_standard,
            savings > tolerance,
            savings >= -tolerance,
        )
        return candidates & (~compare_tax | prefers_itemizing)
