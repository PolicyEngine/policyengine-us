from policyengine_us.model_api import *


class va_medicaid_worker_win_account(Variable):
    entity = Person
    value_type = bool
    label = "Virginia worker meets the WIN account and deposit requirements"
    definition_period = MONTH
    reference = "https://www.dmas.virginia.gov/media/4xfhxvvq/chapter-m03-covered-groups-requirements-10-1-26.pdf#page=104"
    defined_for = StateCode.VA
