from policyengine_us.model_api import *


class fcc_occasional_job_pay(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Irregular pay from occasional small jobs for Lifeline"
    documentation = (
        "For 2012 through 2015, enter irregular pay from occasional small jobs "
        "already counted in this person's income. Report each dollar only once. "
        "Blank or zero leaves the amount unidentified and subtracts nothing."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2012-03-02/pdf/2012-4978.pdf",
        "https://www.govinfo.gov/content/pkg/CFR-2015-title47-vol3/pdf/CFR-2015-title47-vol3-sec54-400.pdf",
    )
