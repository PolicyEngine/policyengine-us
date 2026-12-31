from policyengine_us.model_api import *


class months_receiving_social_security_disability(Variable):
    value_type = int
    entity = Person
    label = "Number of months person has received social security disability"
    definition_period = YEAR
    documentation = (
        "Months of Social Security disability benefits received. The count has "
        "no as-of date, so Medicare rules apply it to every month of the year: "
        "24 or more meets the waiting period from January, and fewer than 24 "
        "does not meet it in any month (has_als waives the wait). Medicare "
        "starts in the 25th month of benefits, so when that month falls after "
        "January, enter medicare_part_a_enrolled for each month of the year."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/426#b"
