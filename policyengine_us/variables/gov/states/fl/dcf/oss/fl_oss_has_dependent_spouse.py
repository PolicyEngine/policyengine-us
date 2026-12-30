from policyengine_us.model_api import *


class fl_oss_has_dependent_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Florida OSS ineligible spouse in the community"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://web.archive.org/web/20151223225959id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2600.pdf#page=57",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=57",
    )
    documentation = """
    The resident has an ineligible spouse living in the community who is
    neither eligible for nor receiving Temporary Cash Assistance. The
    allocation formula tests the community dependents' combined income.
    """
