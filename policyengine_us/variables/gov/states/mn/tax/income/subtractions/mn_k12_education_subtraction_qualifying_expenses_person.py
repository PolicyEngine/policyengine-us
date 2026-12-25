from policyengine_us.model_api import *


class mn_k12_education_subtraction_qualifying_expenses_person(Variable):
    value_type = float
    entity = Person
    label = "Minnesota K-12 Education Subtraction qualifying expenses for this child"
    documentation = (
        "Expenses for this qualifying child that otherwise qualify for the "
        "Minnesota K-12 Education Subtraction. The credit reads only the tax "
        "unit's k12_tuition_and_fees, less mn_k12_subtraction_only_expenses, "
        "so enter that total too. The subtraction "
        "takes off the expenses the credit used, in proportion, unless these "
        "records already leave them out of that total. If the records add up "
        "to more than the total, the larger sum counts as the expenses. For "
        "example, with a total of $1,000 and a record of $3,000, the credit "
        "uses $1,000 and the subtraction gets $2,000. Once any qualifying "
        "child in the tax unit has a positive record, the subtraction uses only "
        "these records and never the rest of that total, so the records must "
        "then cover every child."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.4",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1m-25.pdf#page=5",
    )
