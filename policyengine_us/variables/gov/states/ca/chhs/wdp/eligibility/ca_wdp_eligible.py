from policyengine_us.model_api import *


class ca_wdp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "California 250 Percent Working Disabled Program eligible"
    definition_period = YEAR
    documentation = (
        "Both income tests must pass together in more than six months. "
        "Counting starts with the first payment. If a later month has pay, "
        "January is stored as zero and monthly entries leave more than $0.50 "
        "of annual wages unaccounted for, the rest goes to the one missing "
        "month. It goes to January if January itself or several months are "
        "missing or January was set in Python code after the household was "
        "built. Enter every month to settle this. "
        "Under 19, passing both tests carries through the rest of the year "
        "or through the month of the 19th birthday. "
        "Eligibility for California's 250% Working Disabled Program. The model "
        "covers disability status without an SGA screen, paid work, net family "
        "income below 250% FPL, an SSI/SSP income screen without the worker's "
        "earnings, SSI/SSP immigration status, and current and historical asset "
        "limits. County enrollment verification and temporary unemployment "
        "continuation are not modeled."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/xml/CFR-2025-title42-vol4-sec435-926.xml",
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/medi-cal/non-magi/250-percent-wdp.html",
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        return (
            person("ca_wdp_disability_eligible", period)
            & person("ca_wdp_work_eligible", period)
            & person("ca_wdp_income_eligible", period)
            & person("ca_wdp_ssi_ssp_income_eligible", period)
            & person("ca_wdp_immigration_status_eligible", period)
            & person("ca_wdp_asset_eligible", period)
        )
