from policyengine_us.model_api import *


class va_medicaid_worker_nonwork_conditions_date(Variable):
    entity = Person
    value_type = date
    default_value = date.min
    label = "Date Virginia MEDICAID WORKS nonemployment requirements were met"
    definition_period = ETERNITY
    documentation = (
        "Enter the date all requirements other than employment were met for "
        "this application, including the documented request or signed "
        "agreement. If omitted, assume the waiting month has passed."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/h4zmrctu/m03-4-1-26.pdf#page=82",
        "https://www.dmas.virginia.gov/media/4xfhxvvq/chapter-m03-covered-groups-requirements-10-1-26.pdf#page=107",
    )
