from policyengine_us.model_api import *


class tx_mbi_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid Buy-In gross wages and net self-employment earnings"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1110",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820210",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/e-3100-types-earned-income",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-5100-income-verification",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-111",
    )

    def formula(person, period, parameters):
        # E-3120 and E-3130 count wages and net business earnings.
        business = add(
            person, period, ["self_employment_income", "sstb_self_employment_income"]
        )
        profit = business + add(
            person,
            period,
            ["farm_operations_income", "partnership_self_employment_net_earnings"],
        )
        # SI 00820.210 preserves losses and profits below the SE tax threshold.
        net = where(
            person("self_employment_tax", period) > 0,
            person("taxable_self_employment_income", period),
            profit,
        )
        return person("ssi_earned_income", period) + net - business
