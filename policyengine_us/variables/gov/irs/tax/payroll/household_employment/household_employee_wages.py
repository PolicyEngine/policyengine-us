from policyengine_us.model_api import *


class household_employee_wages(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Cash wages paid to household employees"
    documentation = (
        "Enter the cash wages you paid to household employees who each received "
        "at least the annual threshold ($2,800 in 2025). Include all qualifying "
        "wages, not just the excess. Cap each employee's entry at the Social "
        "Security wage base before adding them. This can understate Medicare "
        "tax above the base."
    )
    reference = "https://uscode.house.gov/us/usc/t26/s3121/"
