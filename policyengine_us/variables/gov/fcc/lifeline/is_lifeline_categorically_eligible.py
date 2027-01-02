from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.ny.hhs.medicaid.ny_non_magi_daca_medicaid_eligible import (
    medicaid_enrollment_for_wic_and_lifeline,
)
from policyengine_us.variables.gov.usda.school_meals.is_school_meal_categorically_eligible import (
    _school_meal_child_categorical_eligibility,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_countable_income import (
    calculated_meal_income,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_fpg import (
    current_guideline_and_ratio,
    meal_input_mask,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    whole_dollar_ratio_limit,
)


def own_meal_income(spm_unit, period, parameters):
    name = "school_meal_countable_income"
    entered = meal_input_mask(spm_unit, name, period)
    income = spm_unit(name, period)
    if entered.any() and not entered.all():
        calculated = calculated_meal_income(spm_unit, period, parameters)
        income = where(entered, income, calculated)
    return income, entered


def ratio_without_income(spm_unit, period, income, entered_income):
    supplied = reported(spm_unit, "fcc_fpg_ratio", period)
    if not supplied.any():
        return supplied
    # Meal income includes TANF. A payment inferred from absent earnings
    # cannot itself establish that the family supplied a source of income.
    modeled_tanf = where(
        reported(spm_unit, "tanf", period), 0, spm_unit("tanf", period)
    )
    return supplied & ((income == 0) | (~entered_income & (income == modeled_tanf)))


def federal_free_lunch(spm_unit, period, parameters):
    reported_lunch = spm_unit("received_federal_free_lunch", period)
    person = spm_unit.members
    in_school = person("is_in_k12_school", period)
    participating = spm_unit.any(in_school) & spm_unit(
        "takes_up_school_meals_if_eligible", period
    )
    if not participating.any():
        return reported_lunch

    # SNAP and TANF already qualify directly. The annual household meal
    # category would also count December-only TANF in 2016 and evaluate
    # state withheld-grant rules. Use the independent federal routes here.
    household = spm_unit.household("is_homeless", period) | (
        spm_unit("fdpir", period) > 0
    )
    child = _school_meal_child_categorical_eligibility(person, period, parameters)
    entered_category = np.zeros(spm_unit.count, dtype=bool)
    if has_input_for_period(
        spm_unit.simulation, "meets_school_meal_categorical_eligibility", period
    ):
        entered_category |= spm_unit(
            "meets_school_meal_categorical_eligibility", period
        )
    if has_input_for_period(
        spm_unit.simulation, "is_school_meal_categorically_eligible", period
    ):
        entered_category |= spm_unit.any(
            in_school & person("is_school_meal_categorically_eligible", period)
        )
    categorical = household | spm_unit.any(in_school & child)
    guideline, ratio = current_guideline_and_ratio(spm_unit, period, parameters)
    limit = whole_dollar_ratio_limit(
        parameters(period).gov.usda.school_meals.income.limit.FREE,
        guideline,
        ratio.dtype,
    )
    within_limit = ratio <= limit
    income, supplied = own_meal_income(spm_unit, period, parameters)
    entered_income = supplied | meal_input_mask(
        spm_unit, "school_meal_fpg_ratio", period
    )
    gross_limit = np.rint(guideline.astype(np.float64) * limit)
    if supplied.any():
        # Other units' stored ratios can reflect a padded zero.
        within_limit = where(entered_income, within_limit, income <= gross_limit)

    # 7 CFR 245.3 uses gross income. Restore the exclusions already
    # deducted by fcc_gross_income_person in 2015 before testing the limit.
    gross = np.round(person("fcc_gross_income_person", period).astype(np.float64), 2)
    if period.start.year == 2015:
        for name in ("fcc_student_aid_in_income", "fcc_occasional_job_pay"):
            gross += np.round(max_(0, person(name, period)).astype(np.float64), 2)
    gross_ok = np.rint(spm_unit.sum(gross) * 100) <= gross_limit * 100
    ratio_only = (
        ratio_without_income(spm_unit, period, income, supplied) & ~entered_income
    )
    if ratio_only.any():
        gross_ok &= ~ratio_only | (spm_unit("fcc_fpg_ratio", period) <= limit)
    modeled = gross_ok & (categorical | within_limit)
    entered = entered_category | (entered_income & within_limit)
    return reported_lunch | (participating & (entered | modeled))


class is_lifeline_categorically_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Categorically eligible for Lifeline"
    documentation = "Meets Lifeline program participation requirements"
    definition_period = YEAR
    reference = [
        # 47 CFR 54.409(a): income and program-based qualification.
        "https://www.govinfo.gov/content/pkg/CFR-2015-title47-vol3/pdf/CFR-2015-title47-vol3-sec54-409.pdf",
        "https://www.law.cornell.edu/cfr/text/47/54.409#a",
        "https://code.dccouncil.gov/us/dc/council/laws/26-189",
        # 47 CFR 54.409(b): Tribal-specific programs add to the routes in (a).
        "https://www.law.cornell.edu/cfr/text/47/54.409#b",
    ]

    def formula(spm_unit, period, parameters):
        eligible = other_lifeline_programs(spm_unit, period, parameters)
        programs = parameters(period).gov.fcc.lifeline.categorical_eligibility
        if "tanf" not in programs:
            return eligible
        any_report, listed_report = tanf_reports(spm_unit, period, parameters)
        # TANF can miss income supplied only as a gross total.
        person = spm_unit.members
        entered_gross = spm_unit.any(
            reported(person, "irs_gross_income", period)
            | reported(person, "fcc_gross_income_person", period)
        )
        supplied_ratio = reported(spm_unit, "fcc_fpg_ratio", period)
        if supplied_ratio.any():
            income, supplied = own_meal_income(spm_unit, period, parameters)
            entered_gross |= ratio_without_income(spm_unit, period, income, supplied)
        annual = (
            (spm_unit("tanf", period) > 0)
            & ~(any_report & ~listed_report)
            & (~entered_gross | reported(spm_unit, "tanf", period))
        )
        tribal = spm_unit.household("is_on_tribal_land", period)
        return eligible | annual | listed_report | (tribal & any_report)


def tanf_reports(spm_unit, period, parameters):
    any_report = np.zeros(spm_unit.count, dtype=bool)
    listed_report = np.zeros(spm_unit.count, dtype=bool)
    for month in period.get_subperiods(MONTH):
        receipt = spm_unit("receives_tanf", month)
        any_report |= receipt
        if (
            "receives_tanf"
            in parameters(month).gov.fcc.lifeline.categorical_eligibility
        ):
            listed_report |= receipt
    return any_report, listed_report


def other_lifeline_programs(spm_unit, period, parameters):
    p = parameters(period).gov.fcc.lifeline
    household = spm_unit.household
    is_on_tribal_land = household("is_on_tribal_land", period)
    # Monthly TANF reports limit the discount only when no other route applies.
    programs = p.categorical_eligibility
    special = {
        "medicaid_enrolled",
        "liheap",
        "tanf",
        "receives_tanf",
        "received_federal_free_lunch",
    }
    other_programs = [name for name in programs if name not in special]
    non_tribal_lifeline_programs = any_month(spm_unit, period, other_programs)
    tribal_programs = p.tribal_categorical_eligibility
    # Annual amounts have no receipt month. Use the January list.
    if "liheap" in programs and has_input_for_period(
        spm_unit.simulation, "liheap", period
    ):
        # Modeled regular payments only start in 2023.
        non_tribal_lifeline_programs |= spm_unit("liheap", period) > 0
    if "tanf" in programs:
        tribal_programs = [
            name for name in tribal_programs if name not in ("tanf", "receives_tanf")
        ]
    if "received_federal_free_lunch" in programs:
        non_tribal_lifeline_programs |= federal_free_lunch(spm_unit, period, parameters)
    if "medicaid_enrolled" in programs:
        # D.C. Law 26-189 § 5123 provides local Alliance coverage.
        # Under 47 CFR 54.409(a)(2), the same person must qualify
        # for federal Medicaid and be enrolled in the District.
        person = spm_unit.members
        in_dc = person.household("state_code_str", period) == "DC"
        enrolled = medicaid_enrollment_for_wic_and_lifeline(person, period)
        federal_status = person(
            "is_federal_medicaid_immigration_status_eligible", period
        )
        non_tribal_lifeline_programs |= spm_unit.any(
            enrolled & (~in_dc | federal_status)
        )
    tribal_lifeline_programs = any_month(spm_unit, period, tribal_programs)
    # 47 CFR 54.409(b): households on Tribal lands qualify through the
    # standard programs in (a) or through the Tribal-specific programs.
    return non_tribal_lifeline_programs | (is_on_tribal_land & tribal_lifeline_programs)
