from policyengine_us.model_api import *


class part_d_lis_impairment_work_expense_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Qualifying impairment-related work expense exclusion for Extra Help"
    definition_period = YEAR
    unit = USD
    documentation = (
        "SSA's impairment-related work expense amount for the determination "
        "period for an SSDI beneficiary under 65 whose disability does not include "
        "blindness. Supply the qualifying standard or verified amount."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3325"
