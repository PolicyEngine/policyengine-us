from policyengine_us.model_api import *


class fl_oss_dependent_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Florida OSS countable income of community dependents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://web.archive.org/web/20151223225959id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2600.pdf#page=57",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=57",
    )
    documentation = """
    Combined monthly earned and unearned income after applicable disregards
    for the spouse and children counted in the allocation. The community
    unit may live outside the resident's modeled household. Enter the net
    amount from steps 2 through 4 of section 2640.0131.05.
    """
