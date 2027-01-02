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
        "one month. Always enter the year's total in wages_outside_work_study. "
        "Before the first monthly entry of each calendar year, SNAP generally "
        "counts a twelfth of that total each month, up to a twelfth of this "
        "year's wages. A monthly entry replaces that share "
        "and carries forward to later blank months in the same year. Enter $0 "
        "for no pay. The default, -1, means no entry and uses the annual share. "
        "If wages vary and the state does not average them, enter all twelve "
        "months, including zeros. Leave monthly entries blank for steady pay "
        "or if the state averages the wages over the full year (7 CFR "
        "273.10(c)(3)). For an average over part of the year, enter that "
        "average for those months and $0 for the others. This input has no "
        "effect on a person who "
        "isn't a participant (is_federal_work_study_participant)."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(3)",
    )
