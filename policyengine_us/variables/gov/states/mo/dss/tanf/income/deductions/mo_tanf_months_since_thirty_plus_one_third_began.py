from policyengine_us.model_api import *


class mo_tanf_months_since_thirty_plus_one_third_began(Variable):
    value_type = int
    entity = Person
    label = "Months since the Missouri TANF $30 plus one-third disregard began"
    definition_period = MONTH
    documentation = (
        "Full months between the first month of this earner's current $30 plus "
        "one-third disregard and the calculation month. Zero in the first month, "
        "and four in the first month of the $30-only disregard. The $30-only "
        "months count whether or not they are used. Return to zero only when "
        "Missouri allows a new $30 plus one-third period."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-15-30/",
    )
    defined_for = StateCode.MO
