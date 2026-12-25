from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.tools.state_eitc_helpers import (
    calculate_eitc_like_amount,
    has_eitc_qualifying_child,
)


class co_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://leg.colorado.gov/sites/default/files/te19_colorado_earned_income_tax_credit.pdf",
        # C.R.S. 39-22-123.5 pays a percentage of the federal IRC 32 credit.
        "https://leg.colorado.gov/sites/default/files/images/olls/crs2023-title-39.pdf",
        # IRC 32(c)(3)(A) applies the IRC 152(c) qualifying-child definition.
        "https://www.law.cornell.edu/uscode/text/26/32#c_3_A",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        federal_eitc = tax_unit("eitc", period)
        person = tax_unit.members
        age = person("age", period)
        has_tin = has_taxpayer_number(person, period)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        filer_has_tin = tax_unit.sum(is_head_or_spouse & ~has_tin) == 0
        federal_identification = person(
            "meets_eitc_identification_requirements", period
        )
        filer_has_federal_identification = (
            tax_unit.sum(is_head_or_spouse & ~federal_identification) == 0
        )
        # Same qualifying-child test as the federal eitc_child_count, with an
        # ITIN accepted in place of a Social Security number.
        qualifying_child_with_tin = person("is_eitc_qualifying_child", period) & has_tin
        child_count_with_tin = tax_unit.sum(qualifying_child_with_tin)
        # The federal demographic test with these children counted. A unit
        # with none in the count falls back on eitc_demographic_eligible,
        # which from 2021 passes a filer who has any qualifying child
        # (IRC 32(c)(1)(A)(i)) and otherwise applies the childless age and
        # dependency rules.
        demographic_eligible = (child_count_with_tin > 0) | tax_unit(
            "eitc_demographic_eligible", period
        )
        # Former IRC 32(c)(1)(F) barred a parent if no qualifying child could
        # be counted (through 2020).
        eligibility = parameters(period).gov.irs.credits.eitc.eligibility
        if eligibility.qualifying_child_without_identification_bar:
            demographic_eligible &= ~(
                has_eitc_qualifying_child(tax_unit, period)
                & (child_count_with_tin == 0)
            )
        itin_eitc = calculate_eitc_like_amount(
            tax_unit,
            period,
            parameters,
            child_count_with_tin,
            demographic_eligible,
            filer_has_tin,
        )

        specified_student = person("is_full_time_college_student", period) | person(
            "is_part_time_college_student", period
        )
        specified_student |= person("technical_institution_student", period)
        homeless_or_foster = person("was_in_foster_care", period) | person.household(
            "is_homeless", period
        )
        p_u25 = parameters(
            period
        ).gov.states.co.tax.income.credits.eitc.under_25_expansion
        under_25_age_eligible = (
            ((age >= p_u25.min_age) & (age < p_u25.max_age) & ~specified_student)
            | (p_u25.eligible_at_max_age & (age == p_u25.max_age))
            | (
                (age >= p_u25.homeless_or_foster_min_age)
                & (age < p_u25.max_age)
                & homeless_or_foster
            )
        )
        # C.R.S. 39-22-123.5(2.7) applies from the 2022 income tax year.
        under_25_demographic_eligible = p_u25.in_effect & tax_unit.any(
            is_head_or_spouse & under_25_age_eligible
        )
        under_25_eitc = calculate_eitc_like_amount(
            tax_unit,
            period,
            parameters,
            0,
            under_25_demographic_eligible,
            filer_has_federal_identification,
        )
        p = parameters(period).gov.states.co.tax.income.credits
        state_eitc = max_(federal_eitc, max_(itin_eitc, under_25_eitc))
        return state_eitc * p.eitc.match
