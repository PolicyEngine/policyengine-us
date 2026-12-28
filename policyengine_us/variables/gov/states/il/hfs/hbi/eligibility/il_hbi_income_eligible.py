from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.hfs._yearly_countable_income import (
    use_entered_amount,
    yearly_countable_income,
)


class il_hbi_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Illinois Health Benefits for Immigrants income eligibility"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://hfs.illinois.gov/medicalclients/healthbenefitsforimmigrants.html",
        "https://www.dhs.state.il.us/page.aspx?item=161600",
        "https://hfs.illinois.gov/medicalprograms/allkids/about.html",
    )
    # Illinois HBI has different income limits and methodologies by age group:
    # - Children (0-18): Up to 318% FPL (All Kids, uses MAGI)
    # - Adults (42-64): Up to 138% FPL (HBIA, uses MAGI)
    # - Seniors (65+): Up to 100% FPL (HBIS, uses AABD methodology)
    #
    # Per Illinois DHS, HBIS follows AABD community eligibility criteria
    # for income counting, which differs from MAGI.

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.hfs.hbi.eligibility

        age = person("age", period)

        # Age thresholds
        is_child = age <= p.child.max_age
        is_adult = (age >= p.adult.min_age) & (age <= p.adult.max_age)
        is_senior = age >= p.senior.min_age

        # Get appropriate income level based on age group
        # Children and adults use MAGI, seniors use AABD methodology
        magi_income_level = person("medicaid_income_level", period)
        earned, other = yearly_countable_income(person, period, parameters, senior=True)
        stored = person("il_hbi_senior_countable_income", period).astype(float)
        income = use_entered_amount(earned + other, stored * 100)
        fpg = person.spm_unit("spm_unit_fpg", period).astype(float) * 100
        level = person("il_hbi_senior_income_level", period).astype(float)
        income = use_entered_amount(income, level * fpg)

        # Select appropriate income limit based on age
        income_limit = select(
            [is_child, is_adult, is_senior],
            [
                p.child.income_limit,
                p.adult.income_limit,
                p.senior.income_limit,
            ],
            default=0,  # Ages 19-41 not covered
        )

        return where(
            is_senior, income <= fpg * income_limit, magi_income_level <= income_limit
        )
