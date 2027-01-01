from policyengine_us.model_api import *


class ky_ktap_timely_new_job(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky K-TAP earnings from qualifying new employment reported on time"
    documentation = "Applies in each month of the job, including after a job loss."
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/titles/921/002/016/"
    defined_for = StateCode.KY
