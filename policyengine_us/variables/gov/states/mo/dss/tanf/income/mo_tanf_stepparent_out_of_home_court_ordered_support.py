from policyengine_us.model_api import *


class mo_tanf_stepparent_out_of_home_court_ordered_support(Variable):
    value_type = float
    entity = Person
    label = (
        "Missouri TANF stepparent's court-ordered support paid outside the household"
    )
    documentation = (
        "Monthly court-ordered child support and alimony the stepparent "
        "actually pays for recipients living outside their household."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-45/"
    )
    defined_for = StateCode.MO
