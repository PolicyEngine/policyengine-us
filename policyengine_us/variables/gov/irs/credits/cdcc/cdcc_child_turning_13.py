from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class cdcc_child_turning_13(Variable):
    value_type = bool
    entity = Person
    label = "Additional child qualifying for the federal care credit before turning 13"
    definition_period = YEAR
    documentation = (
        "Enter an age under 13 in a month or a birth month showing the child "
        "was under 13 during the year. Enter only care before the birthday in "
        "the child's annual pre_subsidy_childcare_expenses. The model has no "
        "monthly charge and uses that amount without prorating it."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s21/#b-1",
        "https://uscode.house.gov/us/usc/t26/s21/#e-5",
        "https://uscode.house.gov/us/usc/t26/s152/#c",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title26-vol1/xml/CFR-2025-title26-vol1-sec1-21-2.xml",
    )

    def formula(person, period, parameters):
        limit = parameters(period).gov.irs.credits.cdcc.eligibility.child_age
        # Keep the shared annual count unchanged. A child
        # already qualifying through incapacity cannot count twice.
        candidate = (
            (person("age", period) == limit)
            & person("is_irs_qualifying_child", period)
            & person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
            & ~person("is_cdcc_eligible", period)
            & ~person("is_tax_unit_head_or_spouse", period)
            & ~person.tax_unit(
                "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
            )
        )
        if not candidate.any():
            return candidate
        month = person("social_security_birth_month", period)
        day = person("social_security_birth_day", period)
        # January alone cannot rule out a January 1 birthday.
        birthday = ((month > 1) & (month <= MONTHS_IN_YEAR)) | (
            (month == 1) & (day > 1) & (day <= 31)
        )
        under_age = np.logical_or.reduce(
            [each_age_in_month(person, m) < limit for m in period.get_subperiods(MONTH)]
        )
        return candidate & (birthday | under_age)
