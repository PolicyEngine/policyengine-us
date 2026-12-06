from policyengine_us.model_api import *


class mo_tanf_five_year_bar_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from Missouri Temporary Assistance's five-year waiting period"
    definition_period = MONTH
    documentation = (
        "Set for a qualified noncitizen with an entry or service exception "
        "that the model cannot infer. This includes presence in the United "
        "States before August 22, 1996, and the manual's exceptions for "
        "active duty members, veterans, qualifying spouses or unmarried "
        "dependent children, unmarried surviving spouses, and US-born children."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-15/",
    )
    defined_for = StateCode.MO
