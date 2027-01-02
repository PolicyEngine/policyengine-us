from policyengine_us.model_api import *


class in_tanf_is_nonrecipient(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Receives no Indiana TANF though in the SPM unit"
    documentation = (
        "Biological and legal parents cannot opt out. A stepparent or another "
        "nonparent caretaker can apply only for the children. "
        "Grant participation uses each person's "
        "latest entry through the benefit month. Enter false to resume "
        "participation."
    )
    # PDF pages 21-23
    reference = "https://www.in.gov/fssa/dfr/files/3200.pdf#page=21"
