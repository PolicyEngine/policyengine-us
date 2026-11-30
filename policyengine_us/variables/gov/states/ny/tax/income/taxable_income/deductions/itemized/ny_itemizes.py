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
    overrides = {"ny_itemizes": np.full(tax_unit.count, itemizes, dtype=bool)}
    if itemizes:
        # Before 2018, federal itemization depends on NYC tax under the
        # proposed election. Set the deduction before testing that election.
        overrides["ny_deductions"] = max_(
            tax_unit("ny_itemized_deductions", period),
            tax_unit("ny_standard_deduction", period),
        )
    return get_override_branch(
        tax_unit.simulation,
        "ny_itemizing" if itemizes else "ny_not_itemizing",
        period,
        overrides,
    )


def require_matching_spouse_elections(tax_unit, period, elects):
    filing_status = tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    if not (separate & elects).any():
        return elects

    # Without marital units in a household situation, Core can put
    # unrelated filers in one default unit.
    situation = tax_unit.simulation.situation_input
    if (
        situation is not None
        and not {"marital_unit", "marital_units"} & situation.keys()
    ):
        return elects

    person = tax_unit.members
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
    electing_head = separate_head & tax_unit.project(elects)
    split = couple & (marital_unit.sum(electing_head) != 2)
    return elects & ~tax_unit.any(separate_head & split)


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
        "The deduction must exceed the standard deduction. Before 2018, "
        "only federal itemizers may elect. For City residents and filers "
        "with tuition expenses, compare State and City tax under both "
        "elections. On a tie, filers with tuition take the standard "
        "deduction. Spouses filing separate New York returns must both elect."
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
        candidates = may_itemize & (itemized > standard)
        in_nyc = tax_unit.any(tax_unit.members.household("in_nyc", period))
        # NYC's refundable school tax credit can shrink with taxable income
        # even when neither choice includes a tuition benefit.
        compare_tax = candidates & ((tuition > 0) | in_nyc)
        if not compare_tax.any():
            return require_matching_spouse_elections(tax_unit, period, candidates)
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
        tax_if_not_itemizing = tax_the_election_moves(not_itemizing, period, credits)
        # Preserve the larger deduction on a tie without a tuition credit.
        tolerance = 0.01
        savings = tax_if_not_itemizing - tax_if_itemizing
        prefers_itemizing = where(
            tuition > 0, savings > tolerance, savings >= -tolerance
        )
        elects = candidates & (~compare_tax | prefers_itemizing)
        return require_matching_spouse_elections(tax_unit, period, elects)
