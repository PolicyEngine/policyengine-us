from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class OregonWFHDCEligibilityCategory(Enum):
    YOUNGEST = "Youngest"  # under 3 years old
    YOUNG = "Young"  # between 3 and 6 years old
    OLD = "Old"  # between 6 and 13 years old
    DISABLED_TEENS = (
        "Disabled teenagers"  # disabled teenagers that are between 13 and 18 years old
    )
    DISABLED_ADULTS = "Disabled adults"  # disabled adults that are over 18 years old
    NONE = "None"


class or_wfhdc_eligibility_category(Variable):
    value_type = Enum
    possible_values = OregonWFHDCEligibilityCategory
    entity = TaxUnit
    label = "Oregon working family household and dependent care credit percentage table column"
    definition_period = YEAR
    defined_for = "or_wfhdc_eligible"
    reference = "https://www.oregon.gov/dor/forms/FormsPubs/publication-or-wfhdc-tb_101-458_2021.pdf#page=1"
    default_value = OregonWFHDCEligibilityCategory.NONE

    def formula(tax_unit, period, parameters):
        # Column determined by age of youngest child and whether they have a disability.

        p = parameters(period).gov.states["or"].tax.income.credits.wfhdc.age_range
        # Get the age of the youngest qualifying child.
        person = tax_unit.members
        age = person("age", period)
        # ORS 315.264(2) uses the youngest qualifying individual. A child of
        # a return on which a filer can be claimed as a dependent is not one,
        # so that child does not set the column.
        p_wfhdc = parameters(period).gov.states["or"].tax.income.credits.wfhdc
        qualifying = person("or_wfhdc_qualifying_individual", period)
        excluded_child = (
            person("is_tax_unit_dependent", period)
            & (age <= p_wfhdc.child_age_limit)
            & ~qualifying
        )
        # OR-WFHDC-TB uses January 1 age for the rate column. Missing
        # January ages fall back to each person's annual age.
        if period.start.year >= 2021:
            age = where(qualifying, each_age_in_month(person, period.first_month), age)
        age = where(excluded_child, np.inf, age)
        min_age = tax_unit.min(age)

        # Determine if the youngest qualifying individual is disabled.
        # The household has at least one qualifying individual because they are WFHDC eligible.
        disabled = person("is_disabled", period)
        disabled_rank = person.get_rank(tax_unit, age, disabled)
        youngest_and_disabled = disabled_rank == -1

        # This will be true if any child with the lowest age is disabled.
        youngest_is_disabled = tax_unit.sum(youngest_and_disabled) > 0
        if period.start.year >= 2016:
            # ORS 315.264(2), for tax years from 2016: the column follows the
            # youngest qualifying individual, not the youngest person on the
            # return. From 14 on that is only somebody with a disability.
            # Children up to 13 set it as before: one of 13 may have been 12 on
            # January 1, and a custodial parent's child qualifies even when the
            # other parent claims the exemption (IRC 21(e)(5)).
            possible_child = age < p_wfhdc.child_age_limit + 2
            # Schedule OR-WFHDC, 2019 line 19 and 2024–25 line 14.
            if period.start.year >= 2019:
                possible_child = possible_child & person(
                    "eitc_child_lived_with_taxpayer_more_than_half_year", period
                )
            column_person = qualifying | possible_child
            # The table goes by the age on January 1, if ages are entered by month.
            january_age = each_age_in_month(person, period.first_month)
            min_age = tax_unit.min(where(column_person, january_age, np.inf))
            youngest_is_disabled = min_age < np.inf
        conditions = [
            min_age < p.youngest,
            min_age < p.young,
            min_age < p.old,
            (min_age < p.oldest) & youngest_is_disabled,
            youngest_is_disabled,
        ]
        values = [
            OregonWFHDCEligibilityCategory.YOUNGEST,
            OregonWFHDCEligibilityCategory.YOUNG,
            OregonWFHDCEligibilityCategory.OLD,
            OregonWFHDCEligibilityCategory.DISABLED_TEENS,
            OregonWFHDCEligibilityCategory.DISABLED_ADULTS,
        ]
        return select(conditions, values, default=OregonWFHDCEligibilityCategory.NONE)
