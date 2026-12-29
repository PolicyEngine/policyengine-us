"""Filers whom the model marks as dependents on a New Mexico return."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES,
    dependent_positive_income,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    BUSINESS_LOSS_SOURCES,
)

# The 40% deduction for net capital gains and the deduction for certain
# dependents start in tax year 2019 (2019 HB6, sections 14, 15 and 59(A)).
FIRST_YEAR = 2019


def joint_income_candidates(person, period, parameters):
    """Income of each possible survivor and couple, in whole cents."""
    irs = parameters(period).gov.irs
    sources = irs.gross_income.sources

    def cents(name):
        return np.rint(person(name, period).astype(np.float64) * 100)

    other = business = capital = 0
    for source in sources:
        for name in DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES.get(source, [source]):
            amount = cents(name)
            if name in BUSINESS_LOSS_SOURCES:
                business = business + amount
            elif name == "non_sch_d_capital_gains":
                capital = max_(0, amount)
            else:
                other = other + max_(0, amount)
    if "capital_gains" in sources:
        # Use the separate sources unless a different net amount was supplied.
        long_term = person("long_term_capital_gains", period)
        short_term = person("short_term_capital_gains", period)
        capital = capital + where(
            person("capital_gains", period) == long_term + short_term,
            cents("long_term_capital_gains") + cents("short_term_capital_gains"),
            cents("capital_gains"),
        )

    # Unlike the dependent gross income test, the AGI comparison includes
    # taxable care benefits (IRC 129) and each person’s IRA deduction (IRC 219).
    if "taxable_dependent_care_benefits" in sources:
        other = other + cents("taxable_dependent_care_benefits")
    other = other - cents("traditional_ira_deduction")

    # Net both spouses' amounts before applying IRC 1211(b) and 461(l).
    loss = irs.ald.loss

    def net(gains, trade):
        return max_(gains, -100 * loss.capital.max["JOINT"]) + max_(
            trade, -100 * loss.max["JOINT"]
        )

    pair = person.marital_unit
    return other + net(capital, business), pair.sum(other) + net(
        pair.sum(capital), pair.sum(business)
    )


def filers_marked_as_dependents(tax_unit, period, parameters):
    """The return's filers among the members marked as dependents.

    The model takes heads and spouses from adults only, so it marks a minor
    who files their own return, and a spouse under 18, as dependents. An entry
    has to show who the filers are. Otherwise nobody is named here, and the
    return keeps the model's roles. So does every return before tax year 2019.

    Returns one value for each person, whether they are such a filer, and one
    for each tax unit, whether the state return is right once they count as
    filers in every New Mexico rule.
    """
    person = tax_unit.members
    filer = ~person("is_tax_unit_dependent", period)
    if period.start.year < FIRST_YEAR:
        return np.zeros_like(filer), np.zeros_like(tax_unit.any(filer))
    adult_filer = person("is_tax_unit_head_or_spouse", period)
    status = tax_unit("filing_status", period)
    joint = status == status.possible_values.JOINT
    separate = status == status.possible_values.SEPARATE

    # Start from the adults with a role, or else from the oldest member. A
    # spouse shares a two-person marital unit with that person on this return.
    has_adult = tax_unit.any(adult_filer)
    age = person("age", period)
    oldest = age == tax_unit.project(tax_unit.max(age))
    first = where(tax_unit.project(has_adult), adult_filer, oldest)
    marital_unit = person.marital_unit
    married = marital_unit.nb_persons() == 2
    tax_unit_id = tax_unit.members_entity_id
    couples = (
        married
        & marital_unit.any(first)
        & (marital_unit.min(tax_unit_id) == marital_unit.max(tax_unit_id))
    )
    # Two couples can have oldest members of the same age. A dependent's income isn't
    # in the return's adjusted gross income, so the couple whose income it is, within a
    # dollar, files, even if somebody else has more. Without such a couple, look at the
    # one with more income.
    agi = tax_unit("adjusted_gross_income", period)
    return_agi = tax_unit.project(agi)
    income = dependent_positive_income(person, period, parameters)
    joint_income = couples * marital_unit.sum(income)
    richest = couples & (joint_income == tax_unit.project(tax_unit.max(joint_income)))
    # Keep the existing fallback when no joint candidate matches. A zero
    # target on this return cannot be supplied by a different return.
    any_couple = tax_unit.any(couples)
    compare = joint & (agi > 0) & any_couple
    target = np.rint(return_agi.astype(np.float64) * 100)
    if compare.any():
        individual, pair = joint_income_candidates(person, period, parameters)
    else:
        individual = pair = np.zeros_like(target)
    gap = where(
        couples & (joint_income > return_agi / 2),
        abs(joint_income - return_agi),
        np.inf,
    )
    net_gap = where(couples & (pair > target / 2), abs(pair - target) / 100, np.inf)
    gap = where(tax_unit.project(compare), net_gap, gap)
    closest = tax_unit.min(gap)
    matches = (gap < 1) & (gap == tax_unit.project(closest))
    income_is_agi = tax_unit.any(matches)
    survivor_match = tax_unit.any(~couples & (abs(individual - target) < 100))
    use_net = compare & (income_is_agi | (has_adult & survivor_match))
    use_pair = tax_unit.project(use_net)
    couple = where(tax_unit.project(income_is_agi), matches, richest)
    # Beside an adult with a role, a spouse under 18 files on a joint return. Two
    # spouses under 18 without an adult are the filers if the return has nobody else,
    # or if it is a joint one and nobody else on it has income, or if the entries show
    # it: their income is the return's adjusted gross income, or it is most of it and
    # nobody else has more income than the two together. Otherwise they can be the
    # dependents of a younger filer, or of one whose spouse died in the year, and the
    # return keeps the model's roles.
    # Each matched two-person unit contributes its net income once.
    couple_income = tax_unit.sum(couple * where(use_pair, pair / 200, income))
    income = where(use_pair, individual / 100, income)
    comparison_agi = where(use_net, np.rint(agi.astype(np.float64) * 100) / 100, agi)
    return_agi = tax_unit.project(comparison_agi)
    has_income = person("dependent_gross_income", period) > 0
    others_have_income = tax_unit.any(~couple & has_income)
    others_have_more = tax_unit.any(
        ~couple & (income > tax_unit.project(couple_income))
    )
    couple_has_most = (
        (income_is_agi | ~others_have_more)
        & (couple_income > comparison_agi / 2)
        & (couple_income < comparison_agi + 1)
    )
    shown = ~others_have_income | couple_has_most
    # If the entries don't show which of two couples files, both count, as long as
    # nobody else on the return has income.
    couple = where(tax_unit.project(shown), couple, couples)
    only_couples_have_income = ~tax_unit.any(~couples & has_income)
    alone = tax_unit.nb_persons() == 2
    two_filers = any_couple & where(
        has_adult, joint, alone | (joint & (shown | only_couples_have_income))
    )
    # Somebody else can be the filer who claims that couple, or who claims the oldest
    # member, married to a person on another return. The entries show it if one member
    # has more income than they have and most of the return's adjusted gross income:
    # a dependent's income isn't in it. This is evidence about filing, not
    # a support test. IRC 152(d)(1)(C) requires over half support for a
    # qualifying relative. A qualifying child must not provide over half
    # their own support (IRC 152(c)(1)(D)). A joint filer can be a survivor.
    claimed = where(tax_unit.project(any_couple), richest, oldest & married)
    claimed = where(use_pair & tax_unit.project(income_is_agi), matches, claimed)
    claimed_income = where(use_net, couple_income, tax_unit.sum(claimed * income))
    # A child with slightly more income cannot displace a closer couple.
    closer_couple = use_pair & (
        tax_unit.project(closest) < abs(individual - target) / 100
    )
    provider = (
        ~claimed
        & ~closer_couple
        & (income > tax_unit.project(claimed_income))
        & (income > return_agi / 2)
        & (income < return_agi + 1)
    )
    provider_files = (
        (has_adult == joint) & tax_unit.any(claimed) & (tax_unit.sum(provider) == 1)
    )
    provider &= tax_unit.project(provider_files)
    # Without that marital unit, another member of a joint return can be the
    # spouse or, in the year a spouse died, a dependent (IRS Publication 501:
    # "you can file a joint return for yourself and your deceased spouse").
    one_filer = (tax_unit.nb_persons() == 1) | (
        ~joint & ~any_couple & (tax_unit.sum(first) == 1)
    )
    # The oldest member can be the dependent of a younger filer, whatever the
    # years between them. IRC 152(c)(3)(B) waives the age test for a disabled
    # child, and 152(d)(1) has none for a person with gross income below the
    # exemption amount. Someone entered as unrelated to the filer isn't the
    # filer. The same entries fit a parent under 18 with little income, so that
    # return keeps the model's roles too. So does the return of an adult entered
    # as a dependent beside other members. Entered roles make the filer a head,
    # whatever their age.
    irs = parameters(period).gov.irs
    can_be_dependent = (
        person("is_permanently_and_totally_disabled", period)
        | ~person("is_related_to_head_or_spouse", period)
        | (person("dependent_gross_income", period) < irs.income.exemption.amount)
    )
    oldest_can_be_dependent = (tax_unit.nb_persons() > 1) & tax_unit.any(
        oldest & can_be_dependent
    )
    one_filer = one_filer & ~oldest_can_be_dependent
    named = where(
        tax_unit.project(two_filers), couple, first & tax_unit.project(one_filer)
    )
    named = where(tax_unit.project(provider_files), provider, named)
    no_filer = ~tax_unit.any(filer)
    spouse_missing = joint & (tax_unit.sum(filer) == 1)
    second_filer = tax_unit.project(spouse_missing) & (
        person("is_child", period) | provider
    )
    named = named & ~filer & (tax_unit.project(no_filer) | second_filer)
    named &= ~tax_unit.project(joint & tax_unit("tax_unit_roles_supplied", period))

    # Another separate return in the household can be the spouse's. Only a
    # shared marital unit settles that, and only if both returns show who files.
    # The child income tax credit counts a disabled minor as a child of their
    # own return and doesn't pair them with their spouse, so it isn't the lawful
    # one where the couple has a child.
    on_separate_return = tax_unit.project(separate)
    separate_filer = on_separate_return & (person("is_tax_unit_head", period) | named)
    spouses = (marital_unit.nb_persons() == 2) & (marital_unit.sum(separate_filer) == 2)
    other_return = person.household.sum(on_separate_return) > tax_unit.project(
        tax_unit.nb_persons()
    )
    spouse_on_other_return = (
        (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(on_separate_return) == 2)
        & (marital_unit.min(tax_unit_id) != marital_unit.max(tax_unit_id))
    )
    unpaired = ~spouses & (other_return | spouse_on_other_return)
    with_child = spouses & marital_unit.any(tax_unit.project(tax_unit.nb_persons() > 1))
    disabled = marital_unit.any(
        named & person("is_permanently_and_totally_disabled", period)
    )
    named = named & ~(separate_filer & (unpaired | (with_child & disabled)))

    # The rest of the return also reads the model's roles. It leaves the
    # income of these filers out of adjusted gross income unless that is
    # entered, works out the earned income credit without their earnings and
    # with them as children, and doesn't see that another return can claim
    # them, which changes the standard deduction.
    unseen = named & ~adult_filer
    claimable = tax_unit.any(
        unseen & person("claimable_as_dependent_on_another_return", period)
    )
    # A dependent with enough earnings has the full standard deduction (IRC
    # 63(c)(5)), so the return is right. With other members it isn't: a
    # dependent has no dependents (IRC 152(b)(1)), and the model counts them.
    standard_deduction = tax_unit("standard_deduction", period)
    dependent = irs.deductions.standard.dependent
    earnings = tax_unit.sum(
        unseen * person("standard_deduction_worksheet_earned_income_person", period)
    )
    full_deduction = (tax_unit.nb_persons() == 1) & (
        earnings + dependent.additional_earned_income >= standard_deduction
    )
    # The model also leaves out their larger standard deduction if they are blind or
    # 65, and works out a filer's taxable Social Security, which New Mexico
    # exempts, without their income.
    senior = person("is_senior", period)
    left_out = tax_unit.any(
        unseen & (person("is_blind", period) | senior)
        | (filer | named) & (person("social_security", period) > 0)
    )
    # New Mexico's medical care expense deduction counts the premiums they pay
    # on a settled return. Premiums can also make itemizing the better choice,
    # or give a filer of 65 the medical expense exemption and credit.
    premiums = tax_unit.sum(
        named * person("medical_expense_health_insurance_premiums", period)
    )
    itemized = premiums + tax_unit("total_itemized_taxable_income_deductions", period)
    itemizes = (premiums > 0) & (itemized > standard_deduction)
    left_out |= itemizes | ((premiums > 0) & tax_unit.any(senior))
    agi_entered = has_input_for_period(
        tax_unit.simulation, "adjusted_gross_income", period
    )
    # New Mexico's working families credit also goes to a taxpayer who would be
    # eligible "but for the identification number requirement" (2021 HB291,
    # section 2), but the model leaves children without a number out of it. A
    # claimed filer without one has the lower limit for no children, and the
    # model still gives them an exemption and a rebate above it. Settling such a
    # return could move its state tax further from the law.
    child = ~(filer | named) & person("is_eitc_qualifying_child", period)
    claimed = unseen & person("claimable_as_dependent_on_another_return", period)
    no_number = tax_unit.any(
        (child | claimed) & ~person("eitc_identification_accepted", period)
    )
    filers = tax_unit.sum(filer | named)
    settled = (
        agi_entered
        & (agi > tax_unit("eitc_agi_limit", period))
        & where(joint, filers == 2, (filers == 1) & ~separate)
        & (~claimable | full_deduction)
        & ~left_out
        & ~no_number
    )
    # A larger deduction must not lower a state tax that is already too low.
    # It can't where the standard deduction covers all income. On a return
    # without any filer, the missing credits only make the tax too high,
    # unless the child income tax credit counts a disabled filer as a child.
    # Where that credit stays, or hides an amount left out, nothing moves.
    untaxed = agi <= standard_deduction
    others = tax_unit.nb_persons() > tax_unit.sum(named)
    own_child = tax_unit.any(
        named & person("is_permanently_and_totally_disabled", period)
    ) & (others | left_out | (premiums > 0))
    # A spouse who files separately has no standard deduction if the other
    # itemizes (IRC 63(c)(6)(A)), which the model doesn't see here.
    usable = (
        settled
        | untaxed
        | (no_filer & ~claimable & ~own_child & ~(separate & itemizes))
    )
    return named & tax_unit.project(usable), settled


def claimed_couple(tax_unit, marked):
    """A couple on this return with a marked filer outside their marriage."""
    pair = tax_unit.members.marital_unit
    unit = tax_unit.members_entity_id
    return (
        tax_unit.project(tax_unit.any(marked))
        & (pair.nb_persons() == 2)
        & (pair.min(unit) == pair.max(unit))
        & ~pair.any(marked)
    )


def missed_dependents(tax_unit, period, parameters, marked, settled):
    """Members of a claimed couple counted as filers on a survivor's return."""
    person = tax_unit.members
    status = tax_unit("filing_status", period)
    survivor = (
        settled & (status == status.possible_values.JOINT) & (tax_unit.sum(marked) == 1)
    )
    missed = claimed_couple(tax_unit, marked) & ~person("is_tax_unit_dependent", period)
    if not (survivor & tax_unit.any(missed)).any():
        return np.zeros_like(marked)
    # Gains alone could equally belong to a child of the couple whose
    # wages are missing. Complete roles already settle the federal count.
    individual, _ = joint_income_candidates(person, period, parameters)
    target = np.rint(tax_unit("adjusted_gross_income", period).astype(np.float64) * 100)
    accounted_for = tax_unit.any(
        marked
        & (person("employment_income", period) > 0)
        & (individual == tax_unit.project(target))
    )
    return missed & tax_unit.project(survivor & accounted_for)


def minor_spouses_with_joint_amounts(tax_unit, period, parameters):
    """Filers under 18 whose separate return is worked out with their spouse's.

    A separate return gets half of the child income tax credit of the joint
    return. That takes both adjusted gross incomes, so they have to be entered.
    A couple with a capital loss is left out, because a joint return nets it
    against the other spouse's gains.
    """
    named, _ = filers_marked_as_dependents(tax_unit, period, parameters)
    person = tax_unit.members
    status = tax_unit("filing_status", period)
    separate = tax_unit.project(status == status.possible_values.SEPARATE)
    marital_unit = person.marital_unit
    spouses = (marital_unit.nb_persons() == 2) & (
        marital_unit.sum(separate & (person("is_tax_unit_head", period) | named)) == 2
    )
    loss = tax_unit.any(person("capital_losses", period) > 0)
    agi_entered = has_input_for_period(
        tax_unit.simulation, "adjusted_gross_income", period
    )
    return named & spouses & ~marital_unit.any(tax_unit.project(loss)) & agi_entered


def filers_not_children(tax_unit, period, parameters):
    """Filers marked as dependents whom no child credit may count as a child."""
    if period.start.year < FIRST_YEAR:
        # Nobody is named before then, and the first years lack values below.
        return tax_unit.members.filled_array(False)
    named, settled = filers_marked_as_dependents(tax_unit, period, parameters)
    only_filers = tax_unit.sum(named) == tax_unit("tax_unit_dependents", period)
    return (named & tax_unit.project(settled | only_filers)) | (
        minor_spouses_with_joint_amounts(tax_unit, period, parameters)
    )


def premiums_of_marked_filers(tax_unit, period, parameters):
    """Health insurance premiums that filers marked as dependents pay.

    Counts settled returns only, and leaves out what the self-employed health
    insurance deduction took (IRC 162(l)(3)).
    """
    named, settled = filers_marked_as_dependents(tax_unit, period, parameters)
    person = tax_unit.members
    premiums = person("medical_expense_health_insurance_premiums", period) - person(
        "self_employed_health_insurance_ald_excluded_premiums", period
    )
    return settled * tax_unit.sum(named * premiums)
