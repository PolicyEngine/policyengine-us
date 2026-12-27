from policyengine_us.model_api import *


class ca_tanf_countable_income_recipient(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs countable income for payment computation"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/earned-income-disregards.html"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income.disregards.recipient
        # Amounts are stored in single precision. Restore each one to the cent.
        earned, db_unearned, other_unearned = [
            np.round(spm_unit(source, period).astype(np.float64), 2) / MONTHS_IN_YEAR
            for source in (
                "ca_tanf_earned_income",
                "ca_tanf_db_unearned_income",
                "ca_tanf_other_unearned_income",
            )
        ]

        # Flat exclusion only applies to disability-based unearned income and earned income.
        countable_db_unearned = max_(db_unearned - p.flat, 0)
        remaining_flat_exclusion = max_(p.flat - db_unearned, 0)
        countable_earned = max_(earned - remaining_flat_exclusion, 0) * (
            1 - p.percentage
        )

        return (
            countable_earned + countable_db_unearned + other_unearned
        ) * MONTHS_IN_YEAR
