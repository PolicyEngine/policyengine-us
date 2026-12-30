from policyengine_us.model_api import *


class fl_oss_dependent_children(Variable):
    value_type = int
    entity = Person
    label = "Florida OSS number of dependent children in the community"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://web.archive.org/web/20151223225959id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2600.pdf#page=57",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=57",
    )
    documentation = """
    Number of the resident's qualifying minor children living in the
    community who are neither eligible for nor receiving Temporary Cash
    Assistance. For a spouse and children at home, include unmarried
    children under 18. The allocation formula tests their combined income.
    """
