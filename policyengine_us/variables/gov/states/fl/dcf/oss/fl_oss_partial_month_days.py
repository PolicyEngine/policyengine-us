from policyengine_us.model_api import *


class fl_oss_partial_month_days(Variable):
    value_type = int
    entity = Person
    label = "Florida OSS days of care in a partial placement month"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://web.archive.org/web/20151223225959id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2600.pdf#page=64",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=64",
    )
    documentation = """
    For admission after the first day in the month of application or a later
    month, enter the days from admission through month-end, inclusive.
    Leave at zero for a full month or placement before the application month.
    """

    def formula(person, period, parameters):
        # An admission in one month must not reduce later payments.
        return 0
