from policyengine_us.model_api import *


class us_govt_interest_person(Variable):
    value_type = float
    entity = Person
    label = "Interest on U.S. government obligations for each person"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Interest on U.S. government obligations such as U.S. savings bonds, U.S. "
        "Treasury bills, and U.S. government certificates, allocated to each person. "
        "From 2024, Montana's subtraction counts only interest that is in federal "
        "income. If federal income leaves out some of the interest because it paid "
        "for higher education, enter that part in us_bonds_for_higher_ed too."
    )
