"""The month from which a household's entries qualify it for broadband aid."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.usda.school_meals.is_school_meal_categorically_eligible import (
    _school_meal_child_categorical_eligibility,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_daily_subsidy import (
    _school_meal_tiers_without_household_category,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    SchoolMealTier,
    compute_school_meal_tier,
)

MEALS = "is_approved_for_free_or_reduced_price_school_meals"
# Benefits on the FCC's lists that the model has month by month.
BY_MONTH = (
    "snap",
    "receives_snap",
    "ssi",
    "receives_ssi",
    "wic",
    "receives_wic",
    "receives_tanf",
)
# Reported receipt, which each person or each SPM unit answers by month.
PERSON_ANSWERS = ("receives_ssi", "receives_wic")
UNIT_ANSWERS = ("receives_snap", "receives_tanf")
UNIT_MEAL_TIERS = (
    "school_meal_tier",
    "school_meal_breakfast_tier",
    "school_meal_lunch_tier",
)
CHILD_MEAL_TIERS = ("school_meal_child_breakfast_tier", "school_meal_child_lunch_tier")
NO_MONTH = MONTHS_IN_YEAR + 1


def entered(spm_unit, name, period):
    """Units with an entry above zero for this yearly variable."""
    if not has_input_for_period(spm_unit.simulation, name, period):
        return np.zeros(spm_unit.count, dtype=bool)
    return spm_unit(name, period) > 0


def last_own_answer(spm_unit, name, month):
    """Units whose own latest answer up to this month reports the benefit.

    Once another home answers for a month, the engine stores false for a blank.
    An earlier answer still carries forward, as it does for the home alone.
    """
    group = spm_unit.members if name in PERSON_ANSWERS else spm_unit
    simulation = spm_unit.simulation
    answer = np.zeros(group.count, dtype=bool)
    entries = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    for entry in sorted(entries, key=lambda known: known.start):
        if entry.start <= month.start:
            answer = where(reported(group, name, entry), group(name, entry), answer)
    return spm_unit.any(answer) if name in PERSON_ANSWERS else answer


def medicaid_left_blank(spm_unit, period):
    """Units with a blank for a Medicaid-eligible member beside another entry."""
    person = spm_unit.members
    if not has_input_for_period(spm_unit.simulation, "medicaid_enrolled", period):
        return np.zeros(spm_unit.count, dtype=bool)
    blank = ~reported(person, "medicaid_enrolled", period)
    return spm_unit.any(blank & person("is_medicaid_eligible", period))


def first_month(spm_unit, period, programs):
    """The first month with one of the programs, 1 for a yearly program."""
    by_month = [name for name in programs if name in BY_MONTH]
    by_year = [name for name in programs if name not in BY_MONTH]
    first = np.full(spm_unit.count, NO_MONTH)
    if by_year:
        first = where(add(spm_unit, period, by_year) > 0, 1, first)
    if "medicaid_enrolled" in by_year:
        first = where(medicaid_left_blank(spm_unit, period), 1, first)
    if by_month:
        for number, month in enumerate(period.get_subperiods(MONTH), 1):
            received = add(spm_unit, month, by_month) > 0
            for name in by_month:
                if name in PERSON_ANSWERS + UNIT_ANSWERS:
                    received = received | last_own_answer(spm_unit, name, month)
            first = where((first == NO_MONTH) & received, number, first)
    return first


def first_month_of_lifeline_programs(spm_unit, period, parameters):
    p = parameters(period).gov.fcc.lifeline
    first = first_month(spm_unit, period, p.categorical_eligibility)
    tribal = first_month(spm_unit, period, p.tribal_categorical_eligibility)
    on_tribal_land = spm_unit.household("is_on_tribal_land", period)
    return where(on_tribal_land, min_(first, tribal), first)


def entered_meals(spm_unit, period):
    """People whose entries give free or reduced-price meals for the year."""
    given = spm_unit.project(
        entered(spm_unit, "free_school_meals", period)
        | entered(spm_unit, "reduced_price_school_meals", period)
    )
    for name in UNIT_MEAL_TIERS + CHILD_MEAL_TIERS:
        if has_input_for_period(spm_unit.simulation, name, period):
            by_child = name in CHILD_MEAL_TIERS
            group = spm_unit.members if by_child else spm_unit
            helped = group(name, period).decode_to_str() != "PAID"
            given = given | (helped if by_child else spm_unit.project(helped))
    return given


def first_month_of_meals(spm_unit, period, parameters):
    """January, unless only SNAP or TANF opened the school meals later."""
    approved = spm_unit(MEALS, period)
    person = spm_unit.members
    in_school = person("is_in_k12_school", period)
    tiers = _school_meal_tiers_without_household_category(spm_unit, period, parameters)
    own_meals = (tiers["breakfast"][1] != "PAID") | (tiers["lunch"][1] != "PAID")
    own_meals = own_meals | entered_meals(spm_unit, period)
    # The pandemic waivers approved nobody, so leave them out.
    tier = compute_school_meal_tier(
        spm_unit,
        period,
        parameters,
        include_federal_waiver=False,
        include_household_category=False,
    )
    own_approval = spm_unit.project(
        tier != SchoolMealTier.PAID
    ) | _school_meal_child_categorical_eligibility(person, period, parameters)
    waiver = spm_unit.project(spm_unit("federal_universal_free_school_meals", period))
    all_year = entered(spm_unit, MEALS, period) | spm_unit.any(
        in_school & where(waiver, own_approval, own_meals)
    )
    # Coverage runs from the first month of SNAP or TANF through December.
    covered = spm_unit("school_meal_categorical_eligibility_months", period)
    starts = where(covered > 0, NO_MONTH - covered, 1)
    receipt = ["snap", "receives_snap", "receives_tanf"]
    starts = min_(starts, first_month(spm_unit, period, receipt))
    return where(approved, where(all_year, 1, starts), NO_MONTH)
