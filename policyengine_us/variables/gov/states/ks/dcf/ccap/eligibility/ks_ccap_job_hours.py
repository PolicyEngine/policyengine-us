from policyengine_us.model_api import *


class ks_ccap_job_hours(Variable):
    value_type = float
    default_value = -1
    entity = Person
    label = "Weekly wage job hours for Kansas CCAP"
    unit = "hour"
    definition_period = YEAR
    reference = "https://content.dcf.ks.gov/ees/keesm/Current/keesm2810.htm#2820"
    documentation = (
        "Enter the wage job's share of usual weekly hours throughout the "
        "reported weeks worked alongside a business. Use -1 if unknown."
    )

    def formula(person, period, parameters):
        return -1
