from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def _ky_ssp_homes(category):
    # A personal care home or a family care home. CIS supports a private home.
    types = category.possible_values
    return (category == types.PCH) | (category == types.FCH)


def _ky_ssp_in_care(category):
    return _ky_ssp_homes(category) | (category == category.possible_values.CIS)


def _ky_ssp_spouse_row(person, period):
    return np.maximum(_ssi_spouse_index(person, period.this_year), 0)


def _ky_ssp_month_before(person, period):
    """The category of the month before, and whether the couple entered it."""
    before = period.last_month
    earlier = person("ky_ssp_category", before)
    # An entry for one household gives everyone else in the run NONE
    # (https://github.com/PolicyEngine/policyengine-core/issues/810), so NONE
    # counts only for a person who entered it.
    shown = (earlier != earlier.possible_values.NONE) | reported(
        person, "ky_ssp_category", before
    )
    return earlier, shown | shown[_ky_ssp_spouse_row(person, period)]


def _ky_ssp_first_month(person, period):
    """Whether MS 2400 counts half of the couple's income for a spouse this month,
    because the separate budgets start in the next one.

    The category of the month before shows it. For a January, that takes an entry
    for December. If the couple has none, the person was there before.
    """
    earlier, known = _ky_ssp_month_before(person, period)
    category = person("ky_ssp_category", period)
    types = category.possible_values
    spouse = _ssi_spouse_index(person, period.this_year)
    partner = np.maximum(spouse, 0)
    home, home_before = _ky_ssp_homes(category), _ky_ssp_homes(earlier)
    cis, cis_before = category == types.CIS, earlier == types.CIS
    in_care_before = home_before | cis_before
    same_arrangement = category == category[partner]
    # C.2: "the first month that the couple is receiving State Supplementation".
    # D.1 and E: "the month the couple cease living together in a household".
    # G.1: "the start month of CIS services".
    first = where(
        same_arrangement,
        (home | cis) & ~(in_care_before & in_care_before[partner]),
        where(home, ~(home_before | home_before[partner]), cis & ~cis_before),
    )
    if period.start.month == 1:
        first = first & known
    return first & (spouse >= 0)


def _ky_ssp_share_household(category, partner):
    # 20 CFR 416.1132(a): "An institution is not a household and a household
    # cannot exist within an institution." An institution serves four or more
    # people (20 CFR 416.201), a family care home two or three (MS 1800 B).
    home = _ky_ssp_homes(category)
    family_home = category == category.possible_values.FCH
    return ~(home | home[partner]) | (family_home & family_home[partner])


def _ky_ssp_federal_ssi(person, period, parameters):
    """Federal SSI to deduct, and which couples keep one budget.

    The model's SSI treats two spouses in one household entry as a couple. Under 20
    CFR 416.1801(c), an eligible spouse "was living in the same household" on the
    first day of the month. Without one, each spouse gets the benefit for one person.

    A couple keeps one budget if the entries leave the month before or its SSI open,
    or if only one of two caretaker spouses takes up SSI. Each spouse then has half of
    the couple's income and of both standards, less the SSI that the model pays.
    """
    ssi = person("ssi", period).astype(float)
    category = person("ky_ssp_category", period)
    if not np.any(category != category.possible_values.NONE):
        return ssi, np.zeros(person.count, dtype=bool)
    partner = _ky_ssp_spouse_row(person, period)
    couple = person("ssi_couple_computation_applies", period)
    earlier, known = _ky_ssp_month_before(person, period)
    in_care = _ky_ssp_in_care(category)
    # From February on, nothing entered for the month before can be a gap in the
    # entries or the first month.
    pooled = couple & ~known & (period.start.month > 1) & (in_care | in_care[partner])

    p = parameters(period).gov.ssa.ssi
    given = monthly_input(person, period, "ssi")
    entered = has_input_for_period(person.simulation, "ssi", period)
    if p.abolish_ssi or (given is not None and not entered):
        return ssi, pooled

    def benefit(rate, earned, unearned):
        rate = ssi_living_arrangement_amount(person, period, parameters, rate)
        return rate - _apply_ssi_exclusions_monthly(
            earned, unearned, parameters, period
        )

    earned = max_(
        person("ssi_earned_income", period)
        - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period),
        0,
    )
    own_unearned = person("ssi_unearned_income", period)
    unearned = (
        own_unearned
        + person("ssi_unearned_income_deemed_from_ineligible_parent_monthly", period)
        + person("ssi_in_kind_support_and_maintenance_monthly", period) / 2
    )
    alone = benefit(p.amount.individual, earned, unearned)
    # Someone who doesn't take up SSI is an ineligible spouse. 20 CFR 416.1163(d)
    # and (e)(2) deem their income, without in-kind support (416.1161(a)(11)).
    # 20 CFR 416.1163(b): allocate income to children before the comparison
    # in (d), using the spouse's unearned income first.
    allocation = person("ssi_spousal_deeming_child_allocations", period)
    spouse_unearned = max_(own_unearned[partner] - allocation, 0)
    remaining = max_(allocation - own_unearned[partner], 0)
    spouse_earned = max_(earned[partner] - remaining, 0)
    beside_ineligible = where(
        spouse_earned + spouse_unearned > p.amount.couple - p.amount.individual,
        min_(
            alone,
            benefit(
                p.amount.couple,
                earned + spouse_earned,
                unearned + spouse_unearned,
            ),
        ),
        alone,
    )
    receives = person("is_ssi_eligible", period) & person(
        "takes_up_ssi_if_eligible", period.this_year
    )
    together = where(
        known | (period.start.month > 1),
        _ky_ssp_share_household(earlier, partner),
        _ky_ssp_share_household(category, partner),
    )
    lawful = select(
        [~receives, ~together, ~receives[partner]],
        [0, max_(alone, 0), max_(beside_ineligible, 0)],
        default=person("ssi_if_takes_up", period),
    )
    if entered:
        # An entered amount stands. But a zero may be no entry at all, because an
        # entry for one person gives everyone else in the run zero
        # (https://github.com/PolicyEngine/policyengine-core/issues/810). It leaves
        # the payment open for someone who could have SSI, except at home beside a
        # spouse with an own budget. The zero counts if both spouses are in the same
        # personal care home or both receive community integration.
        unclear = couple & (ssi == 0) & (lawful > 0)
        own_budget = in_care & ~_ky_ssp_first_month(person, period)
        at_home = category == category.possible_values.NONE
        unclear = unclear & ~(at_home & own_budget[partner])
        family_home = category == category.possible_values.FCH
        same_care = in_care & (category == category[partner]) & ~family_home
        return ssi, pooled | ((unclear | unclear[partner]) & ~same_care)
    # Two caretaker spouses who live together pool the SSI that the model pays, also
    # when only one of them takes it up.
    caretaker = category == category.possible_values.CARETAKER
    pooled = pooled | (
        couple
        & together
        & (caretaker & caretaker[partner])
        & (receives != receives[partner])
        & ((ssi + ssi[partner]) != (lawful + lawful[partner]))
    )
    # If the model pays a couple more than that, the larger amount counts. Together
    # with it, the payment then comes to the standard.
    deducted = where(receives & receives[partner], max_(ssi, lawful), lawful)
    return where(couple & ~pooled, deducted, ssi), pooled


def _ky_ssp_own_budget(person, period, parameters):
    # MS 2400 C-E and G count a spouse's own income in a PCH, an FCH or CIS
    # after the first month. MS 2400 A combines the income of a caretaker couple.
    _, pooled = _ky_ssp_federal_ssi(person, period, parameters)
    return (
        person("ssi_couple_computation_applies", period)
        & _ky_ssp_in_care(person("ky_ssp_category", period))
        & ~_ky_ssp_first_month(person, period)
        & ~pooled
    )


def _ky_ssp_countable_earnings(earnings, period, parameters):
    # OMVOLV MS 2000 C: "the $65 and ½ the remainder deduction from earned
    # income."
    p = parameters(period).gov.ssa.ssi.income.exclusions
    return max_(earnings - p.earned, 0) * (1 - p.earned_share)


class ky_ssp_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP countable income"
    documentation = (
        "A spouse in a personal care home, a family care home or community "
        "integration counts their own income after the first month. Other "
        "spouses who are both aged, blind or disabled each count half of the "
        "couple's income. The category of the month before shows which month "
        "is the first, so enter that too, also the December before a January."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # 921 KAR 2:015 §8(8): "The SSI twenty (20) dollar general exclusion
        # shall not be an allowable deduction from income."
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        # OMVOLV MS 2000 C: "The $20 general exclusion from unearned income and
        # deductions for medical expenses are not allowed in State
        # Supplementation."
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=40",
        # OMVOLV MS 2400 C-E and G: "consider ½ as available to each" in the
        # first month, then "Consider only the income of the individual".
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=52",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=53",
    )

    def formula(person, period, parameters):
        # Mirror ssi_countable_income but skip the $20 general exclusion per
        # §8(8). The $65 earned exclusion and 50% earned share still apply.
        both_eligible = person("ssi_couple_computation_applies", period)
        own_budget = _ky_ssp_own_budget(person, period, parameters)
        earned = max_(
            where(
                own_budget,
                person("ssi_earned_income", period),
                person("ssi_marital_earned_income", period),
            )
            - person("ssi_blind_or_disabled_working_student_exclusion", period),
            0,
        )
        # SSI sets one in-kind amount for the couple. Each spouse counts half.
        in_kind = person("ssi_in_kind_support_and_maintenance_monthly", period)
        unearned = where(
            own_budget,
            person("ssi_unearned_income", period) + in_kind / 2,
            person("ssi_marital_unearned_income", period) + in_kind,
        ) + person("ssi_unearned_income_deemed_from_ineligible_parent_monthly", period)
        personal_countable = unearned + _ky_ssp_countable_earnings(
            earned, period, parameters
        )

        spousal_deemed = person(
            "ssi_income_deemed_from_ineligible_spouse_monthly", period
        )
        # NOTE: ssi_countable_income now zeroes only people who are not aged,
        # blind or disabled. This keeps SSI's eligibility gate, which changes
        # nothing because KY SSP requires is_ssi_eligible.
        is_eligible = person("is_ssi_eligible_individual", period.this_year) | person(
            "is_ssi_eligible_spouse", period.this_year
        )
        return where(
            ~is_eligible,
            0,
            where(
                both_eligible & ~own_budget,
                personal_countable / 2,
                personal_countable + spousal_deemed,
            ),
        )
