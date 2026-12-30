from policyengine_us.model_api import *


class monthly_wages_outside_work_study(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    # Core would divide a -1 stored for the year by twelve months.
    quantity_type = STOCK
    default_value = -1
    label = "Work-study participant's wages from other jobs in the month"
    documentation = (
        "The wages that a Federal Work-Study participant receives from other jobs in "
        "one month, for a participant who has such pay in some months only. SNAP "
        "counts the entry in place of a twelfth of wages_outside_work_study, even if "
        "it is more than a twelfth of the year's wages. Enter every month of the "
        "year, with zero for a month without such pay, because the model carries an "
        "entry on to later blank months of the same calendar year only. A year "
        "without an entry uses wages_outside_work_study, so always enter that "
        "yearly amount too. The default, -1, means not entered and goes "
        "back to the yearly amount. Leave it blank for steady pay, or if the state "
        "averages the wages (7 CFR 273.10(c)(3)). It has no effect on a person who "
        "isn't a participant (is_federal_work_study_participant)."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(3)",
    )
