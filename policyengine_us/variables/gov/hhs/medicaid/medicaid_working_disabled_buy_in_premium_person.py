from policyengine_us.model_api import *


class medicaid_working_disabled_buy_in_premium_person(Variable):
    value_type = float
    entity = Person
    label = "Medicaid working disabled Buy-In monthly premium per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://hfs.illinois.gov/medicalprograms/hbwd/premiums.html",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://medicaid.ms.gov/medicaid-coverage/who-qualifies-for-coverage/working-disabled/",
    )

    def formula(person, period, parameters):
        hbwd = person("il_hbwd_premium", period)
        if hbwd.any():
            # 89 Ill. Adm. Code 120.510(b) keeps anybody who qualifies for
            # Medicaid without a spenddown out of HBWD and its premium.
            # il_hbwd_eligible tests that for SSI recipients month by month.
            category = person("medicaid_category", period.this_year)
            groups = category.possible_values
            pays = (
                (category == groups.WORKING_DISABLED_BUY_IN)
                | (category == groups.MEDICALLY_NEEDY)
                | (category == groups.SSI_RECIPIENT)
                | (category == groups.NONE)
            )
            hbwd = where(pays, hbwd, 0)
        return hbwd + add(person, period, ["ca_wdp_premium", "ms_wd_premium"])
