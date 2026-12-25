from policyengine_us.model_api import *


class wa_eceap_child_support_paid(Variable):
    value_type = float
    entity = Person
    label = "Washington ECEAP documented court-ordered child support paid"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Documented child support actually paid to another household under a "
        "legally binding child support order during the income reference period. "
        "Report only payments made by a parent or guardian of an ECEAP "
        "applicant in the family. Negative inputs are ignored. For children "
        "with named parents or guardians, deduct only payments made by a "
        "person they name. Without valid names, payments reduce shared "
        "family income."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=45",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=49",
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=8",
    )
