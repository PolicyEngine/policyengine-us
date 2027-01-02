from policyengine_us.model_api import *
from policyengine_us.tools.annual_reported_input import (
    calculate_annual_reported_input,
)


class foreign_earned_income_exclusion_gross_person_reported(Variable):
    value_type = float
    entity = Person
    label = "Reported own gross foreign earned income and housing exclusions"
    unit = USD
    definition_period = YEAR
    calculate_output = calculate_annual_reported_input
    default_value = -1
    documentation = (
        "Line 43 of the Form 2555 the person files, the line 36 housing "
        "exclusion plus the line 42 foreign earned income exclusion, as "
        "supplied. Each spouse who claims the exclusion files a separate Form "
        "2555, so on a joint return enter each spouse's own line 43. An "
        "amount of zero or more is used as entered. A negative amount, such as "
        "the default -1, means not supplied: "
        "foreign_earned_income_exclusion_gross_person then uses the "
        "return's line 43 for the head of a return with one head or spouse, "
        "and zero otherwise, whatever other people report. On a joint return "
        "that zero means an amount entered only for the return reaches neither "
        "spouse, so Idaho's employment test for military retirement benefits "
        "leaves it out. For example, on a 2025 joint return a retiree of 45 "
        "with $20,000 of domestic wages and $20,000 of excluded foreign wages "
        "has $20,000 of income from employment and no deduction until their "
        "own $20,000 is entered here, and $40,000 and a deduction for $30,000 "
        "of military retired pay after. An entry for a "
        "calendar year applies only to that year, and one keyed by a period "
        "of several years or by a year that starts after January, such as "
        "year:2024:3 or year:2025-07, applies to no year."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/911#a",
        "https://www.irs.gov/pub/irs-prior/f2555--2025.pdf#page=3",
        # Married couples: each spouse figures the exclusion on a separate
        # Form 2555, and the joint return excludes the sum.
        "https://www.irs.gov/pub/irs-prior/i2555--2025.pdf#page=6",
    )
