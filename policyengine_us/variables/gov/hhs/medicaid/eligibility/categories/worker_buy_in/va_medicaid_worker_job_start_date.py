from policyengine_us.model_api import *


class va_medicaid_worker_job_start_date(Variable):
    entity = Person
    value_type = date
    default_value = date.min
    label = "Virginia MEDICAID WORKS actual or verified future employment start date"
    definition_period = ETERNITY
    documentation = (
        "Enter the employment start for this application. Coverage cannot "
        "start before the first full month of employment. If omitted, assume "
        "the start date places no further restriction on coverage."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/h4zmrctu/m03-4-1-26.pdf#page=82",
        "https://www.dmas.virginia.gov/media/4xfhxvvq/chapter-m03-covered-groups-requirements-10-1-26.pdf#page=107",
    )
