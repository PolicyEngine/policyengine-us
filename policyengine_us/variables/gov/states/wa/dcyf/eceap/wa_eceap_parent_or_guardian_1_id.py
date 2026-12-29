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
        "entered. Enter every such parent or guardian: with only one "
        "entered, the other's income is left out. Name actual guardians, not "
        "somebody who only claims the child for tax. Enter person_id for "
        "everybody in the household, nonzero and distinct. When neither is "
        "entered and an unrelated placement or reported family size adjusts "
        "the assessment, known resident parent links supply the parents. "
        "Unresolved links leave the shared assessment in place. With links "
        "the count includes the applicant, linked parents and minor siblings "
        "sharing a parent, excluding unrelated placements. Enter "
        "wa_eceap_applicant_family_size for a different PAO-43 count. "
        "Enter child support received on the parent, not on the child."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
    )
