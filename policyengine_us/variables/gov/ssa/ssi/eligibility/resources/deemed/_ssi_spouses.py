from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    _parent_indices,
    group_member_indices,
    tax_unit_parent_indices,
)


def _ssi_lived_apart(person, period):
    """Whether the year's record says that a couple lived apart for SSI.

    42 USC 1382c(f)(4) treats a spouse or parent who is away only for a duty
    assignment on active duty as living in the household, "in the absence of
    evidence to the contrary". It dates from August 10, 1993, so this applies
    from 1994. A separation entered for either spouse is such evidence. The
    statute names no age. A spouse of 65 or older can have a claim of their
    own, so their record stays as entered.
    """
    unit = person.marital_unit
    apart = (unit.nb_persons() == 2) & unit("marital_unit_lived_apart", period)
    if period.start.year < 1994 or not np.any(apart):
        return apart
    on_duty = person("is_military", period) & ~person("is_ssi_aged", period)
    separated = person("is_separated", period) | person(
        "is_separated_under_decree", period
    )
    return apart & (unit.any(separated) | ~unit.any(on_duty))


def _ssi_established_spouse_indices(person, period, first, second):
    """Rows of each person's co-resident spouse, or -1.

    SSI resource deeming uses this one test for a claimant's spouse
    (416.1202(a)) and a parent's spouse (416.1202(b)). Marriage
    classification uses _ssi_is_married, including spouses living apart.
    For the couple rate (416.1801(c), 416.412), a two-person marital unit
    in one household counts as living together unless its annual history
    records a full year apart. Neither a temporary absence nor the default
    false cohabitation answers on separate returns establish a year apart.
    The same residence test applies to the head and spouse of one tax
    unit who share a marital unit, which covers situations that omit marital
    units (those put everyone in one unit). Parent links that name one as the
    other's parent always rule a pair out. When the simulation has a single
    marital unit, which may be that default group, a pair is also ruled out
    when exactly one of them is a dependent of the tax unit they share (no
    one can claim a spouse), so a default unit never pairs a parent with the
    child they claim. Explicit marital units otherwise stand, whatever tax
    roles the model infers. Ambiguous candidates resolve to no spouse.
    Known limitation: a simulation holding only a married couple in which
    one spouse is the other's tax dependent (as the model infers for a
    married minor when tax roles are omitted) cannot be told apart from a
    default group, so that couple is not treated as married; supply tax roles
    that do not make a spouse a dependent.
    """
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    dependent = person("is_tax_unit_dependent", period)
    joint = head_or_spouse & person.tax_unit("tax_unit_married", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    couple = person.marital_unit.nb_persons() == 2
    apart = _ssi_lived_apart(person, period)
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    possible_default = person.marital_unit.count == 1
    own_index = np.arange(person.count)
    spouse = np.full(person.count, -1, dtype=int)
    candidates = np.zeros(person.count, dtype=int)
    household = person.household
    for position in range(
        int(np.max(household.reference_entity.members_position, initial=-1)) + 1
    ):
        member = household.value_nth_person(position, own_index, default=-1)
        safe = np.maximum(member, 0)
        names_applicant = (first[safe] == own_index) | (second[safe] == own_index)
        named_by_applicant = (first == member) | (second == member)
        same_tax_unit = tax_unit[safe] == tax_unit
        # One claims the other when exactly one of them is a dependent of
        # the tax unit they share; two dependents can be a married couple.
        claims = possible_default & same_tax_unit & (dependent != dependent[safe])
        same_marital_unit = marital_unit[safe] == marital_unit
        shown = (
            (member >= 0)
            & (member != own_index)
            & same_marital_unit
            & ~apart
            & (couple | (joint & head_or_spouse[safe] & same_tax_unit))
            & ~claims
            & ~names_applicant
            & ~named_by_applicant
        )
        spouse = np.where(shown, member, spouse)
        candidates += shown
    return np.where(candidates == 1, spouse, -1)


def _co_resident_spouse_index(person, period):
    """The spouse's row with or without a residence: none in a month apart.

    For state rules that keep spouses a couple without a residence.
    """
    spouse = person("ssi_co_resident_spouse_index", period.this_year)
    if period.unit == MONTH:
        spouse = where(_ssi_spouses_separated(person, period), -1, spouse)
    return spouse


def _ssi_spouse_index(person, period):
    """The spouse's row for SSI: none without a residence or in a month apart."""
    # POMS SI 01310.140 B.1.b and SI 00835.060 B.7 treat spouses
    # without a residence as individuals for both deeming and payment.
    homeless = person.household("is_homeless", period.this_year)
    return where(homeless, -1, _co_resident_spouse_index(person, period))


def _ssi_spouses_separated(person, period):
    """Whether SSI treats the household's spouses as separate for the month.

    Placement in Pennsylvania personal care separates them. So does a month
    in which a public institution bars one of them from SSI: that spouse is
    neither an eligible spouse nor a member of the other's household
    (20 CFR 416.1801(c)).
    """
    separate = person("ssi_public_institution_exclusion_applies", period) | person(
        "ssi_household_separation_applies", period
    )
    spouse = person("ssi_co_resident_spouse_index", period.this_year)
    spouse_separate = (spouse >= 0) & separate[np.maximum(spouse, 0)]
    return (
        person("pa_ssp_personal_care_separation", period) | separate | spouse_separate
    )


def _ssi_monthly_joint_claim(person, period):
    """Apply the month's separation status to the household's joint claim."""
    return person("ssi_claim_is_joint", period) & ~_ssi_spouses_separated(
        person, period
    )


def ssi_abd_couple(person, period, *, separated=False):
    """Co-resident ABD spouses, regardless of citizenship (416.414(b)).

    At home two qualifying spouses are a couple. From 1975 a spouse
    failing the citizenship test is an ineligible spouse and the other
    claims as an individual subject to deeming (416.1801(c), 416.1163).
    Both are individuals without a residence (SI 01310.140 B.1.b) or in
    a month apart (416.1160). With one in covered care, both use their
    own income (416.414(b)(3)), regardless of joint claim status.
    """
    spouse = _ssi_spouse_index(person, period)
    partner = np.maximum(spouse, 0)
    abd = person("is_ssi_aged_blind_disabled", period.this_year)
    pair = (spouse >= 0) & abd & abd[partner]
    # The living arrangement includes a supplied one, as in Medicaid's
    # spouses_split_by_facility. It keeps a temporary stay under 416.212 at home.
    arrangement = person("ssi_federal_living_arrangement", period)
    facility = arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
    split = facility != facility[partner]
    return pair & (split if separated else ~split)


def ssi_separate_budgets(person, period):
    """Whether two aged, blind or disabled spouses have separate budgets this month.

    416.414(b)(3) counts each spouse's own income while a facility separates
    them, also if SSI's citizenship test keeps them from a joint claim
    (416.1801(c)). ``period`` is the month.
    """
    year = period.this_year
    spouse = _ssi_spouse_index(person, year)
    abd = person("is_ssi_aged_blind_disabled", year)
    pair = (spouse >= 0) & abd & abd[np.maximum(spouse, 0)]
    joint = person("ssi_claim_is_joint", year)
    together = where(
        joint,
        person("ssi_couple_computation_applies", period),
        ssi_abd_couple(person, period),
    )
    return _ssi_reported_apart(person, period) | ((joint | pair) & ~together)


def _ssi_reported_apart(person, period):
    """Whether either spouse's entry says that SSI treats them as living apart."""
    apart = person("ssi_household_separation_applies", period)
    spouse = person("ssi_co_resident_spouse_index", period.this_year)
    return apart | ((spouse >= 0) & apart[np.maximum(spouse, 0)])


def _ssi_eligible_apart_from_means(person, period):
    """Aged, blind or disabled and meeting SSI's citizenship condition.

    416.1160(d) makes an ineligible spouse one who 'is not eligible for SSI
    benefits'. The resource test runs before eligibility is known, so this
    tests the conditions that do not depend on it: aged, blind or disabled
    status, and citizenship or qualified-noncitizen status (as is_ssi_eligible
    requires).
    """
    immigration_status = person("immigration_status", period)
    is_citizen = immigration_status == immigration_status.possible_values.CITIZEN
    return person("is_ssi_aged_blind_disabled", period) & (
        is_citizen | person("is_ssi_qualified_noncitizen", period)
    )


def _ssi_resource_couple(person, period):
    """Whether 416.1205(b) combines a joint claim's resources.

    A spouse who fails the citizenship condition prevents a joint claim
    (416.1801(c)). Even with a supplied joint flag, their resources are
    deemed under 416.1202(a), with the ineligible-spouse exclusions.
    """
    eligible = _ssi_eligible_apart_from_means(person, period)
    spouse = np.maximum(_ssi_spouse_index(person, period), 0)
    return _ssi_monthly_joint_claim(person, period) & eligible & eligible[spouse]


def _ssi_absent_spouse_total(person, period, values):
    """The spouse's value, if the couple lived apart all year in one record.

    Take it off a count of the people at home. ``period`` is the year.
    """
    values = np.asarray(values, dtype=float)
    apart = _ssi_lived_apart(person, period)
    if not np.any(apart):
        return np.zeros_like(values)
    unit = person.marital_unit
    home = person.household.reference_entity.members_entity_id
    listed_here = unit.sum(home) - home == home
    return where(apart & listed_here, unit.sum(values) - values, 0)


def _ssi_couple_total(person, period, values):
    """Each person's value plus their co-resident spouse's, if they have one.

    This equals the marital-unit sum for a one-person unit and for a
    two-person unit whose members the spouse test pairs, and adds only the
    spouse when a unit holds more people, as the default unit of a situation
    that omits marital units can. ``period`` is the year of the spouse test.
    The sum is float64, as the marital-unit sum is, so float32 input rounds
    the same way.
    """
    values = np.asarray(values, dtype=float)
    if not np.any(values):
        return values
    spouse = _ssi_spouse_index(person, period)
    return values + where(spouse >= 0, values[np.maximum(spouse, 0)], 0)


def _ssi_couple_income(person, period, variable, *, couple_computation=None):
    """A person's income, plus the spouse's when the couple computation applies.

    416.1802(b)(1) counts an eligible couple's combined income. 416.414(b)(3)
    counts 'each individual's own countable income' in a month one spouse
    spends throughout in a medical treatment facility, from the start of the
    month to its end (416.414(a)(1)). The status and the income are
    both read for ``period``, so a monthly formula follows that month's
    status. An annual formula applies one status to the whole year, the
    status of the year's last month, which is how Core reads a monthly status
    over a year.
    """
    if couple_computation is None:
        couple_computation = person("ssi_couple_computation_applies", period)
    income = person(variable, period)
    if not np.any(income) or not np.any(couple_computation):
        return income
    spouse = np.maximum(_ssi_spouse_index(person, period.this_year), 0)
    return income + where(couple_computation, income[spouse], 0)


def _ssi_couple_larger(person, period, values):
    """The larger of the two spouses' values, for an eligible couple.

    In-kind support and maintenance has one value for an eligible couple
    (20 CFR 416.1147(c)), so support entered for one spouse counts for both.
    Other people keep their own value. ``period`` is the month.
    """
    couple_computation = person("ssi_couple_computation_applies", period)
    if not np.any(values) or not np.any(couple_computation):
        return values
    year = period.this_year
    spouse = np.maximum(_ssi_spouse_index(person, year), 0)
    eligible = _ssi_eligible_apart_from_means(person, year)
    eligible_couple = couple_computation & eligible & eligible[spouse]
    return where(eligible_couple, np.maximum(values, values[spouse]), values)


def _ssi_couple_budget_total(person, period, values, *, couple_computation=None):
    """A couple's total: both spouses' values plus their dependents'.

    A dependent is an unmarried tax dependent who shares the marital unit of
    a couple and the tax unit of the person whose total this is. Another
    couple's dependent and an unrelated member of a default marital unit stay
    out. ``period`` is the year of the spouse test.
    """
    if couple_computation is None:
        couple_computation = person("ssi_couple_computation_applies", period)
    dependent = (
        person("is_tax_unit_dependent", period)
        & (_ssi_spouse_index(person, period) < 0)
        & person.marital_unit.any(couple_computation)
    )
    return _ssi_couple_total(person, period, values) + person.tax_unit.sum(
        where(dependent, values, 0)
    )


def _ssi_is_married(person, period, *, co_resident=False):
    """Marriage classification, optionally limited to co-resident spouses.

    The flags are person-level variables, so a simulation runs the test in
    _ssi_established_marriage once a year however many formulas ask.
    """
    name = "is_ssi_married_and_co_resident" if co_resident else "is_ssi_married"
    return person(name, period.this_year)


def _ssi_established_marriage(person, period, *, co_resident=False):
    """Test each person's marriage, optionally limited to co-resident spouses.

    Legal spouses can live apart (416.1806(a)(1)). A two-person marital
    unit establishes marriage, as does a tax unit's head/spouse pair, even
    when they have separate marital units. A year apart rules out residence
    only for the recorded pair, even if they file jointly.
    Apply the spouse lookup's
    parent-link and default-marital-unit safeguards to both sources;
    ambiguous candidates do not establish marriage.
    """
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    dependent = person("is_tax_unit_dependent", period)
    joint = head_or_spouse & person.tax_unit("tax_unit_married", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    household = person.household.reference_entity.members_entity_id
    couple = person.marital_unit.nb_persons() == 2
    if co_resident:
        marital_unit = person.marital_unit.reference_entity.members_entity_id
        apart = _ssi_lived_apart(person, period)
    possible_default = person.marital_unit.count == 1
    own_index = np.arange(person.count)
    married = np.zeros(person.count, dtype=bool)

    for group, marital_couple in (
        (person.marital_unit, True),
        (person.tax_unit, False),
    ):
        first, second = (
            _parent_indices(person, period, group)
            if marital_couple
            else tax_unit_parent_indices(person, period)
        )
        candidates = np.zeros(person.count, dtype=int)
        for member in group_member_indices(group):
            safe = np.maximum(member, 0)
            same_tax_unit = tax_unit[safe] == tax_unit
            names_applicant = (first[safe] == own_index) | (second[safe] == own_index)
            named_by_applicant = (first == member) | (second == member)
            claims = possible_default & same_tax_unit & (dependent != dependent[safe])
            established = (
                couple
                if marital_couple
                else joint & head_or_spouse[safe] & same_tax_unit
            )
            shown = (
                (member >= 0)
                & (member != own_index)
                & established
                & ~claims
                & ~names_applicant
                & ~named_by_applicant
            )
            if co_resident:
                shown &= household[safe] == household
                shown &= ~(apart & (marital_unit[safe] == marital_unit))
            candidates += shown
        married |= candidates == 1
    return married
