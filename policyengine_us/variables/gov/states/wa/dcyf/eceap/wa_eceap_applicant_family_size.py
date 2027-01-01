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
        "support. Enter a positive count with a valid ECEAP parent ID or "
        "verified applicant cents. With zero, use named parents and supported "
        "relatives identified by resident links or a dependent's return. "
        "Unresolved membership or a shared total keeps the ordinary unit size."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
    )
