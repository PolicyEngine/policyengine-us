from policyengine_us.model_api import *


class wa_eceap_parent_or_guardian_1_id(Variable):
    value_type = int
    entity = Person
    label = "Washington ECEAP applicant parent or guardian 1 ID"
    definition_period = YEAR
    default_value = 0
    documentation = (
        "person_id of a parent or legal guardian of this ECEAP or Birth to "
        "Three applicant who lives in the same household; 0 when not "
        "entered. Name every resident parent or guardian using distinct "
        "nonzero person IDs. A parent under 18 living with their own parent "
        "must be named. An omitted guardian's income can be lost unless "
        "an ordinary parent ID identifies them, which keeps the shared test. "
        "A valid link starts a separate assessment from July 2021 for preschool "
        "or July 2024 for Birth to Three. Enter a family size if links and tax "
        "returns leave membership open. Otherwise the unit is assessed together "
        "when membership is uncertain. Child support can be reported on the "
        "parent or the child."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
    )
