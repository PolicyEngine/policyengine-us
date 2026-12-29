from policyengine_us.model_api import *


class ok_tanf_birth_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Birth month for Oklahoma TANF"
    documentation = (
        "Supply 1 through 12 with birth_year or with age as the age reached "
        "in the calendar year. Zero means the birth month is unavailable."
    )
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2024-perms/24-10%20tanf%20circulation.pdf#page=47"
    defined_for = StateCode.OK
