from policyengine_us.model_api import *


class vt_medicaid_worker_converted_ssdi(Variable):
    entity = Person
    value_type = float
    unit = USD
    label = "Vermont automatic SSDI conversion included in retirement income"
    definition_period = MONTH
    documentation = (
        "Enter the monthly portion of Social Security retirement income that "
        "automatically converted from SSDI. The exclusion applies only to the "
        "second worker income test."
    )
    reference = "https://legislature.vermont.gov/statutes/section/33/019/01902"
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        return 0
