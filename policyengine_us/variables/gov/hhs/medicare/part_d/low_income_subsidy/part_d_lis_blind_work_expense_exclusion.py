from policyengine_us.model_api import *


class part_d_lis_blind_work_expense_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Qualifying blind work expense exclusion for Extra Help"
    definition_period = YEAR
    unit = USD
    documentation = (
        "SSA's blind work expense amount for the determination period for an SSDI "
        "beneficiary under 65 who receives benefits based on blindness. Supply the "
        "qualifying standard or verified amount."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3325"
