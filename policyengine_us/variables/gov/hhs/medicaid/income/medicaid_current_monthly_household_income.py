from policyengine_us.model_api import *


class medicaid_current_monthly_household_income(Variable):
    value_type = float
    entity = Person
    label = "Current monthly Medicaid household income"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "MAGI-based income of this person's whole Medicaid household in the "
        "month the state decides eligibility. Use the application month or, "
        "if the state uses monthly income at renewal, the renewal month. "
        "Include any predictable future income the state counts under "
        "42 CFR 435.603(h)(3). A nonnegative amount, including zero, replaces "
        "one twelfth of annual income in the MAGI Medicaid and CHIP income "
        "tests for this person. It stays fixed when annual earnings change. "
        "The result applies to the whole year, so the annual Medicaid value "
        "is not prorated for months of coverage. Leave unspecified (-1) when "
        "unknown or for an enrollee whose state uses projected annual income."
    )
    reference = "https://www.ecfr.gov/current/title-42/section-435.603"
