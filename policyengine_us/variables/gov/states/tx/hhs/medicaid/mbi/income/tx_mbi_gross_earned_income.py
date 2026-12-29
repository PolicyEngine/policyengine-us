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
        return default_earnings(person, period)


def default_earnings(person, period):
    """E-3120 and E-3130 count wages and annual net business earnings."""
    year = period.this_year
    business = add(
        person, year, ["self_employment_income", "sstb_self_employment_income"]
    )
    profit = business + add(
        person,
        year,
        ["farm_operations_income", "partnership_self_employment_net_earnings"],
    )
    # SI 00820.210 preserves losses and profits below the SE tax threshold.
    net = where(
        person("self_employment_tax", year) > 0,
        person("taxable_self_employment_income", year),
        profit,
    )
    return person("ssi_earned_income", period) + (net - business) / MONTHS_IN_YEAR


def current_earnings(person, period):
    gross = person("tx_mbi_gross_earned_income", period)
    entered = person("tx_mbi_gross_earned_income_entered", period)
    if not entered.any():
        return gross
    return where(entered, gross, default_earnings(person, period))
