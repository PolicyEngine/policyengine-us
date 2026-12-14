from policyengine_us.model_api import *


class ar_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "Arkansas applicant continuously institutionalized since before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when an Arkansas institutional Medicaid LTSS applicant with a "
        "community spouse began their continuous period of institutionalization "
        "before September 30, 1989. Under the Medicare Catastrophic Coverage "
        "Act of 1988 effective-date provision (42 USC 1396r-5 note, P.L. "
        "100-360 § 303(g)(1)(B)) and Arkansas DHS Medical Services Policy "
        "Manual H-201, modern spousal-impoverishment CSRA resource rules apply "
        "only to continuous institutionalizations beginning on or after "
        "September 30, 1989; pre-September 30, 1989 stays receive no modern "
        "CSRA and evaluate only the applicant's own countable resources "
        "against the $2,000 individual limit. Defaults to false each month."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=269",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying across subsequent months.
        return False
