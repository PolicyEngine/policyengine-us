from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ny.hhs.medicaid.ny_non_magi_daca_medicaid_eligible import (
    medicaid_enrollment_for_wic_and_lifeline,
)
from policyengine_us.variables.gov.usda.school_meals.is_school_meal_categorically_eligible import (
    _school_meal_child_categorical_eligibility,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_fpg import (
    current_guideline_and_ratio,
    meal_input_mask,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    whole_dollar_ratio_limit,
)


def federal_free_lunch(spm_unit, period, parameters):
    reported = spm_unit("received_federal_free_lunch", period)
    person = spm_unit.members
    in_school = person("is_in_k12_school", period)
    participating = spm_unit.any(in_school) & spm_unit(
        "takes_up_school_meals_if_eligible", period
    )
    if not participating.any():
        return reported

    # SNAP and TANF already qualify directly. The annual household meal
    # category would also count December-only TANF in 2016 and evaluate
    # state withheld-grant rules. Use the independent federal routes here.
    household = spm_unit.household("is_homeless", period) | (
        spm_unit("fdpir", period) > 0
    )
    child = _school_meal_child_categorical_eligibility(person, period, parameters)
    if has_input_for_period(
        spm_unit.simulation, "meets_school_meal_categorical_eligibility", period
    ):
        household |= spm_unit("meets_school_meal_categorical_eligibility", period)
    if has_input_for_period(
        spm_unit.simulation, "is_school_meal_categorically_eligible", period
    ):
        child |= person("is_school_meal_categorically_eligible", period)
    categorical = household | spm_unit.any(in_school & child)
    guideline, ratio = current_guideline_and_ratio(spm_unit, period, parameters)
    limit = whole_dollar_ratio_limit(
        parameters(period).gov.usda.school_meals.income.limit.FREE,
        guideline,
        ratio.dtype,
    )
    within_limit = ratio <= limit
    income = "school_meal_countable_income"
    if has_input_for_period(spm_unit.simulation, income, period):
        # One unit's entry leaves 0 for the others, which isn't their income.
        within_limit &= meal_input_mask(spm_unit, income, period) | meal_input_mask(
            spm_unit, "school_meal_fpg_ratio", period
        )
    return reported | (participating & (categorical | within_limit))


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
        p = parameters(period).gov.fcc.lifeline
        household = spm_unit.household
        is_on_tribal_land = household("is_on_tribal_land", period)
        # 47 CFR 54.409(a)(2) asks which benefits the household receives. The sign-up
        # month is not an input, so any month counts. A subscriber must report losing
        # the benefit (54.410(d)(3)(ii)), but the discount here runs all year.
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
            non_tribal_lifeline_programs |= spm_unit("tanf", period) > 0
            tribal_programs = [name for name in tribal_programs if name != "tanf"]
        if "receives_tanf" in programs:
            for month in period.get_subperiods(MONTH):
                if (
                    "receives_tanf"
                    in parameters(month).gov.fcc.lifeline.categorical_eligibility
                ):
                    non_tribal_lifeline_programs |= spm_unit("receives_tanf", month)
        if "received_federal_free_lunch" in programs:
            non_tribal_lifeline_programs |= federal_free_lunch(
                spm_unit, period, parameters
            )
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
        return non_tribal_lifeline_programs | (
            is_on_tribal_land & tribal_lifeline_programs
        )
