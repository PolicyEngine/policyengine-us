from policyengine_us.model_api import *


class fl_oss_elects_individual_budget(Variable):
    value_type = bool
    entity = Person
    label = "Florida OSS election to budget spouses separately"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://web.archive.org/web/20150910233745id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2200.pdf#page=42",
        "https://web.archive.org/web/20220116085618id_/https://www.myflfamilies.com/service-programs/access/docs/esspolicymanual/2200.pdf#page=42",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=42",
    )
    documentation = """
    DCF section 2240.0613 lets spouses in the same home choose individual
    OSS budgets. Enter the election for either spouse for each month it
    applies. Spouses who qualify for a joint budget use it by default.
    Their federal SSI claim and actual SSI payments remain unchanged.
    """

    def formula(person, period, parameters):
        return False
