from policyengine_us.model_api import *


class pa_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates that a married Pennsylvania institutional Medicaid "
        "applicant's continuous period of institutionalization began prior to "
        "September 30, 1989. Under 42 USC 1396r-5 effective-date rules "
        "(Pub. L. 100-360 § 303(g)) and 55 Pa. Code § 178.121, modern "
        "spousal-impoverishment combined-resource attribution and CSRA rules "
        "do not apply; only the applicant's own countable resources are "
        "tested against the applicable individual resource limit ($8,000 NMP "
        "or $2,400 MNO). Defaults to False each month."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/055/chapter178/s178.121.html&d=reduce",
    )

    def formula(person, period, parameters):
        return False
