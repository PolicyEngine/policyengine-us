from policyengine_us.model_api import *


class me_eitc_ssn_issued_by_due_date(Variable):
    value_type = bool
    entity = Person
    label = "Work SSN issued by the federal return due date for the Maine EITC"
    documentation = (
        "True if the person's Social Security number valid for work was issued "
        "on or before the federal return due date, including extensions. "
        "Without the IRC 32(m) waiver, Maine's credit requires it. With the "
        "waiver, a late work SSN means that the state counts the children "
        "itself instead of reading a supplied federal credit or child count. "
        "If the person had a timely ITIN and received a work SSN later than "
        "the deadline, set this to false and me_eitc_tin_issued_by_due_date "
        "to true. Assume timely issuance when the date is unknown."
    )
    definition_period = YEAR
    default_value = True
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5219-S.html",
        # IRC 32(m) and Form 1040 EIC Step 1, question 2.
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.htm",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2024.pdf#page=38",
    )

    def formula(person, period, parameters):
        # Each return has its own deadline, so do not carry a prior year forward.
        return np.ones(person.count, dtype=bool)
