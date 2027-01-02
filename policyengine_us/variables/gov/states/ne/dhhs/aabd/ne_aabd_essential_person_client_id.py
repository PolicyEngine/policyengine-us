from policyengine_us.model_api import *


class ne_aabd_essential_person_client_id(Variable):
    value_type = int
    quantity_type = STOCK
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD client for whom this essential person is approved"
    documentation = (
        "For an approved non-spouse essential person, enter the "
        "client's positive person_id, unique in the household. Zero "
        "means no approval. For a couple, identify either client."
    )
    reference = (
        # PDF pages 7-9
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=7",
        # PDF pages 127-130
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=127",
    )
