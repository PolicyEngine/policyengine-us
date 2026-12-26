from policyengine_us.model_api import *


class wa_eceap_parent_or_guardian_2_id(Variable):
    value_type = int
    entity = Person
    label = "Washington ECEAP applicant parent or guardian 2 ID"
    definition_period = YEAR
    default_value = 0
    documentation = (
        "person_id of a parent or legal guardian of this ECEAP or Birth to "
        "Three applicant who lives in the same household; 0 when not "
        "entered. Enter every such parent or guardian: with only one "
        "entered, the other's income is left out. Name actual guardians, not "
        "somebody who only claims the child for tax. Enter person_id for "
        "everybody in the household, nonzero and distinct. When neither is "
        "entered, or neither names somebody in the household, the child is "
        "assessed on the income of the whole SPM unit, which can count "
        "people who aren't the child's parents. Also enter "
        "wa_eceap_applicant_family_size when the SPM unit has anybody "
        "outside this child's PAO-43 family, such as a host. Otherwise the "
        "parents' income is compared with the limit for the whole SPM unit. "
        "Enter child support received on the parent, not on the child."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
    )
