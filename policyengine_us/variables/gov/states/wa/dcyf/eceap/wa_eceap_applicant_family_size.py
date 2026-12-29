from policyengine_us.model_api import *


class wa_eceap_applicant_family_size(Variable):
    value_type = int
    entity = Person
    label = "Washington ECEAP applicant family size"
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Family size of this applicant under PAO-43: people in the home who "
        "are related to the parents or guardians and supported by their "
        "income, with the child and the parents; without hosts, and without "
        "people of 19 or older whose own income covers half or more of their "
        "support. 0, the default, means not entered: the model then uses the "
        "applicant, named parents, siblings through age 18, supported older "
        "siblings and supported related foster children. Own-child counts "
        "can fill gaps in sibling links. Without ECEAP IDs the SPM unit is "
        "assessed together. Both counts exclude unrelated placements."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
    )
