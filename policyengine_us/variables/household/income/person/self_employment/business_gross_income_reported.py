from policyengine_us.model_api import *
from policyengine_us.tools.annual_reported_input import (
    calculate_annual_reported_input,
)


class business_gross_income_reported(Variable):
    value_type = float
    entity = Person
    label = "Reported gross income from businesses"
    unit = USD
    definition_period = YEAR
    calculate_output = calculate_annual_reported_input
    default_value = -1
    documentation = (
        "The person's gross income from businesses before business expenses, "
        "as supplied: the total of line 7 of each Schedule C, gross receipts "
        "less returns and cost of goods sold plus other business income, "
        "with a negative line 7 counted as zero. As with the other income "
        "inputs, leave out income excluded under section 911, which is "
        "entered separately as Form 2555 amounts. An amount of zero or more "
        "is used as entered. A negative amount, such as the default -1, means "
        "not supplied: "
        "business_gross_income then uses this person's net profits, whatever "
        "other people report. An entry for a calendar year applies only to "
        "that year, and one keyed by a period of several years or by a year "
        "that starts after January, such as year:2024:3 or year:2025-07, "
        "applies to no year."
    )
    reference = (
        # Chart A: "Gross income from a business means, for example, the
        # amount on Schedule C, line 7, or Schedule F, line 9."
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=9",
        "https://www.irs.gov/pub/irs-prior/f1040sc--2025.pdf#page=1",
    )
