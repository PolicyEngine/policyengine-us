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
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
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
# Benefits that the model works out for each person or each SPM unit.
PERSON_AMOUNTS = ("pell_grant", "ssi", "wic", "head_start")
UNIT_AMOUNTS = ("snap", "tanf")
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


def hidden_by_entry(spm_unit, name, period):
    """Units that left this blank while another home entered it.

    The engine then stores zero instead of the unit's own result. Nobody can
    tell when it began, so callers count it from the start.
    """
    group = spm_unit.members if name in PERSON_AMOUNTS else spm_unit
    if not has_input_for_period(spm_unit.simulation, name, period):
        return np.zeros(spm_unit.count, dtype=bool)
    own = reported(group, name, period)
    return ~(spm_unit.any(own) if name in PERSON_AMOUNTS else own)


def tanf_hidden_from_wic(spm_unit, month):
    """Units whose own TANF answer WIC misses because another home answered."""
    category = spm_unit.members("wic_category", month)
    could_get_wic = spm_unit.any(category != category.possible_values.NONE)
    own_answer = last_own_answer(spm_unit, "receives_tanf", month)
    return could_get_wic & own_answer & ~spm_unit("receives_tanf", month)


def unmarried_adult_left_open(spm_unit, period):
    """Units with a child and an unmarried adult who may have Medicaid.

    Without parent ids the Medicaid rules can take a partner for the filer's
    child, and they don't count a parent on another return as a caretaker. So
    their no is not taken for an answer if the adult's own income is within the
    poverty guideline and nothing is entered about their Medicaid.
    """
    person = spm_unit.members
    child = person("is_child", period)
    joint = person.tax_unit("tax_unit_is_joint", period)
    married = (joint & person("is_tax_unit_head_or_spouse", period)) | (
        person.marital_unit.nb_persons() == 2
    )
    guideline = person.tax_unit("tax_unit_fpg", period)
    left_open = (
        ~child
        & ~married
        & ~has_parent_ids(person, period)
        & ~person("is_qualifying_child_dependent", period)
        & ~reported(person, "medicaid_enrolled", period)
        & person("takes_up_medicaid_if_eligible", period)
        & (person("irs_gross_income", period) <= guideline)
    )
    return spm_unit.any(child) & spm_unit.any(left_open)


def medicaid_left_blank(spm_unit, period):
    """Units with a blank for a Medicaid-eligible member beside another entry."""
    person = spm_unit.members
    if not has_input_for_period(spm_unit.simulation, "medicaid_enrolled", period):
        return np.zeros(spm_unit.count, dtype=bool)
    blank = ~reported(person, "medicaid_enrolled", period)
    return spm_unit.any(blank & person("is_medicaid_eligible", period))


def qualifies_for_pell(spm_unit, period, parameters):
    """Positive award under the pre-2024 Pell schedule (34 CFR 690.62)."""
    person = spm_unit.members
    p = parameters(period).gov.ed.pell_grant
    cost = np.floor(person("cost_of_attending_college", period))
    efc = max_(0, np.floor(person("pell_grant_efc", period) + 0.5))
    # The payment schedule uses the midpoints of the cost and EFC bands,
    # with a separate column for zero and a final row at the maximum.
    width = p.amount.schedule_band_width
    start = np.floor(cost / width) * width
    row = where(
        cost >= p.amount.max,
        p.amount.max,
        np.floor((start + min_(start + width, p.amount.max)) / 2),
    )
    low = np.floor((efc - 1) / width) * width + 1
    high = min_(low + width - 1, p.efc.max_eligible)
    column = where(efc == 0, 0, np.floor((low + high) / 2))
    # Both the scheduled amount and remaining cost must reach the minimum
    # before proration (20 USC 1070a(b)(3)-(4)).
    return spm_unit.any(
        (person("pell_grant_months_in_school", period) > 0)
        & (efc <= p.efc.max_eligible)
        & (min_(row - column, cost - efc) >= p.amount.min)
    )


def first_month(spm_unit, period, programs, parameters):
    """The first month with one of the programs, 1 for a yearly program."""
    by_month = [name for name in programs if name in BY_MONTH]
    by_year = [name for name in programs if name not in BY_MONTH]
    first = np.full(spm_unit.count, NO_MONTH)
    if by_year:
        first = where(add(spm_unit, period, by_year) > 0, 1, first)
    if "medicaid_enrolled" in by_year:
        left_open = unmarried_adult_left_open(spm_unit, period)
        first = where(medicaid_left_blank(spm_unit, period) | left_open, 1, first)
    for name in by_year:
        if name in PERSON_AMOUNTS + UNIT_AMOUNTS:
            hidden = hidden_by_entry(spm_unit, name, period)
            if (
                name == "pell_grant"
                and hidden.any()
                and not parameters(period).gov.ed.pell_grant.uses_sai
            ):
                # A blank qualifies from January only if the student gets a grant.
                hidden = hidden & qualifies_for_pell(spm_unit, period, parameters)
            if name == "tanf" and hidden.any():
                hidden = (
                    hidden
                    & spm_unit("takes_up_tanf_if_eligible", period)
                    & (spm_unit("tanf_if_takes_up", period) > 0)
                )
            first = where(hidden, 1, first)
    if by_month:
        for number, month in enumerate(period.get_subperiods(MONTH), 1):
            received = add(spm_unit, month, by_month) > 0
            for name in by_month:
                if name in PERSON_ANSWERS + UNIT_ANSWERS:
                    received = received | last_own_answer(spm_unit, name, month)
                else:
                    hidden = hidden_by_entry(spm_unit, name, month)
                    # Keep EBB's treatment of blank SNAP before ACP began.
                    if (
                        name == "snap"
                        and hidden.any()
                        and parameters(period).gov.fcc.acp.amount.standard > 0
                    ):
                        hidden = (
                            hidden
                            & spm_unit("takes_up_snap_if_eligible", period)
                            & (spm_unit("snap_if_takes_up", month) > 0)
                        )
                    received = received | hidden
            if "wic" in by_month:
                received = received | tanf_hidden_from_wic(spm_unit, month)
            first = where((first == NO_MONTH) & received, number, first)
    return first


def first_month_of_lifeline_programs(spm_unit, period, parameters):
    p = parameters(period).gov.fcc.lifeline
    first = first_month(spm_unit, period, p.categorical_eligibility, parameters)
    tribal = first_month(spm_unit, period, p.tribal_categorical_eligibility, parameters)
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
    masked_school = np.zeros(spm_unit.count, dtype=bool)
    if has_input_for_period(spm_unit.simulation, "is_in_k12_school", period):
        blank = ~reported(person, "is_in_k12_school", period)
        # Restore the usual age 5–17 assumption only for missing answers.
        age = person("age", period)
        in_school = where(blank, (age >= 5) & (age <= 17), in_school)
        masked_school = spm_unit.any(blank & in_school)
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
    own = spm_unit.any(in_school & where(waiver, own_approval, own_meals))
    all_year = entered(spm_unit, MEALS, period) | own
    # Household eligibility can restore a masked approval, but its start
    # still depends on the months of assistance below.
    household_category = spm_unit("meets_school_meal_categorical_eligibility", period)
    hidden_category = hidden_by_entry(
        spm_unit, "meets_school_meal_categorical_eligibility", period
    )
    own_receipt = first_month(
        spm_unit, period, ["receives_snap", "receives_tanf"], parameters
    )
    january = period.get_subperiods(MONTH)[0]
    tanf_receipt = first_month(spm_unit, period, ["receives_tanf"], parameters)
    dated_tanf = (
        (spm_unit("tanf", period) > 0)
        & reported(spm_unit, "receives_tanf", january)
        & (tanf_receipt < NO_MONTH)
    )
    own_start = where((spm_unit("tanf", period) > 0) & ~dated_tanf, 1, own_receipt)
    household_category = household_category | (hidden_category & (own_start < NO_MONTH))
    qualifies = own | (spm_unit.any(in_school) & household_category)
    masked = (
        masked_school
        | hidden_by_entry(spm_unit, MEALS, period)
        | hidden_by_entry(spm_unit, "free_school_meals", period)
        | hidden_by_entry(spm_unit, "reduced_price_school_meals", period)
    )
    takes_up = spm_unit("takes_up_school_meals_if_eligible", period)
    approved = approved | (
        masked & qualifies & takes_up & ~reported(spm_unit, MEALS, period)
    )
    # Coverage runs from the first month of SNAP or TANF through December.
    covered = spm_unit("school_meal_categorical_eligibility_months", period)
    starts = where(covered > 0, NO_MONTH - covered, 1)
    starts = where(hidden_category & (covered == 0), own_start, starts)
    # Annual TANF can imply twelve meal months even when receipt began later.
    yearly = [
        name
        for name in parameters(period).gov.usda.school_meals.categorical_eligibility
        if name
        not in (
            "tanf",
            "snap",
            "receives_snap",
            "receives_tanf",
            "reported_snap_or_tanf_before_december",
        )
    ]
    other_yearly = (
        add(spm_unit, period, yearly) > 0
        if yearly
        else np.zeros(spm_unit.count, dtype=bool)
    )
    starts = where(
        dated_tanf
        & ~other_yearly
        & ~reported(spm_unit, "meets_school_meal_categorical_eligibility", period)
        & ~reported(spm_unit, "school_meal_categorical_eligibility_months", period),
        own_receipt,
        starts,
    )
    receipt = ["snap", "receives_snap", "receives_tanf"]
    starts = min_(starts, first_month(spm_unit, period, receipt, parameters))
    first = where(approved, where(all_year, 1, starts), NO_MONTH)
    return first
