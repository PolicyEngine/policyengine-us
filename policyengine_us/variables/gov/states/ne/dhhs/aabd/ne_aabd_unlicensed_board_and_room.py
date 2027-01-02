from policyengine_us.model_api import *


class ne_aabd_unlicensed_board_and_room(Variable):
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD Unlicensed board and room"
    value_type = bool
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=10"
