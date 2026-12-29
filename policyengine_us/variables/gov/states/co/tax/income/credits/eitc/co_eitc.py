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
        # IRC 32(c)(1)(A)(ii)(III): a filer without a qualifying child
        # must not be a dependent of another taxpayer.
        "https://www.law.cornell.edu/uscode/text/26/32#c_1_A_ii",
        # Publication 596: on a joint return, neither spouse may be claimable.
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=18",
        # Part 2(d): qualifying child of another taxpayer.
        "https://tax.colorado.gov/sites/tax/files/documents/DR0104TN_2025.pdf",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.tax.income.credits.eitc
        federal_eitc = tax_unit("eitc", period)
        person = tax_unit.members
        # Both routes use completed ages at the end of the tax year.
        age = np.floor(person("age", period))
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
        # The state routes waive only the identification and age rules. A
        # filer without a qualifying child still must not be a dependent of
        # another taxpayer (IRC 32(c)(1)(A)(ii)(III)); on a joint return
        # neither spouse may be (Publication 596).
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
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
            p.itin_expansion_in_effect & demographic_eligible,
            filer_has_tin,
        )

        specified_student = person("is_full_time_college_student", period) | person(
            "is_part_time_college_student", period
        )
        specified_student |= person("technical_institution_student", period)
        homeless_or_foster = person("was_in_foster_care", period) | person.household(
            "is_homeless", period
        )
        p_u25 = p.under_25_expansion
        under_25_age_eligible = (
            ((age >= p_u25.min_age) & (age < p_u25.max_age) & ~specified_student)
            | (p_u25.eligible_at_max_age & (age == p_u25.max_age))
            | (
                (age >= p_u25.homeless_or_foster_min_age)
                & (age < p_u25.max_age)
                & homeless_or_foster
            )
        )
        under_25_demographic_eligible = (
            p_u25.in_effect
            & tax_unit.any(is_head_or_spouse & under_25_age_eligible)
            & (~filer_is_dependent | has_eitc_qualifying_child(tax_unit, period))
        )
        under_25_eitc = calculate_eitc_like_amount(
            tax_unit,
            period,
            parameters,
            0,
            under_25_demographic_eligible,
            filer_has_federal_identification,
        )
        state_eitc = max_(federal_eitc, max_(itin_eitc, under_25_eitc))
        filer_is_qualifying_child = tax_unit(
            "head_or_spouse_is_qualifying_child_of_another_taxpayer", period
        )
        return state_eitc * p.match * ~filer_is_qualifying_child
