from policyengine_us.model_api import *


class ne_aabd_ssi_application_pending(Variable):
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD applicant awaiting an SSI decision"
    documentation = (
        "The person has applied for SSI and is waiting for the decision. "
        "Report this for each month the application remains pending. "
        "This allows a state budget while payable SSI is not being received."
    )
    value_type = bool
    default_value = False
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=39"

    def formula(person, period):
        # A prior month's entry cannot establish this month's circumstances.
        return np.zeros(person.count, dtype=bool)
