from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def _ky_ssp_homes(category):
    # A personal care home or a family care home. CIS supports a private home.
    types = category.possible_values
    return (category == types.PCH) | (category == types.FCH)


def _ky_ssp_first_month(person, period):
    """Whether MS 2400 counts half of the couple's income for a spouse this month,
    because the separate budgets start in the next one.

    The category of the month before shows it. For a January, that takes an entry
    for December. Without one, the person was there before.
    """
    before = period.last_month
    earlier = person("ky_ssp_category", before)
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
        entered = has_input_for_period(person.simulation, "ky_ssp_category", before)
        # An entry for one household gives everyone else in the run NONE
        # (https://github.com/PolicyEngine/policyengine-core/issues/810). So with
        # several households, NONE for both spouses may be no entry at all.
        shown = earlier != types.NONE
        one_household = person.household.count == 1
        first = first & entered & (shown | shown[partner] | one_household)
    return first & (spouse >= 0)


def _ky_ssp_own_budget(person, period):
    # MS 2400 C-E and G count a spouse's own income in a PCH, an FCH or CIS
    # after the first month. MS 2400 A combines the income of a caretaker couple.
    category = person("ky_ssp_category", period)
    return (
        person("ssi_couple_computation_applies", period)
        & (_ky_ssp_homes(category) | (category == category.possible_values.CIS))
        & ~_ky_ssp_first_month(person, period)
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
        "is the first. For a January, enter the category for December too."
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
        own_budget = _ky_ssp_own_budget(person, period)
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
