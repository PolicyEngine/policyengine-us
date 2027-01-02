from policyengine_us.model_api import *


class household_employee_unemployment_wages(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Household wages subject to federal unemployment tax"
    documentation = (
        "Enter the part of household employee wages subject to federal "
        "unemployment tax, up to $7,000 per employee. Enter zero unless you "
        "paid household employees a combined $1,000 or more in cash in any "
        "calendar quarter of this year or last year."
    )
    reference = "https://uscode.house.gov/us/usc/t26/s3306/"
