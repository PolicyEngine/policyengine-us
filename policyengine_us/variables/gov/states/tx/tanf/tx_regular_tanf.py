from policyengine_us.model_api import *


class tx_regular_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas Temporary Assistance for Needy Families (TANF) regular benefit"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/c-110-tanf",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("tx_tanf_payment_standard", period)
        countable_income = spm_unit("tx_tanf_countable_income", period)
        p = parameters(period).gov.states.tx.tanf
        used = spm_unit.any(
            spm_unit.members("tx_tanf_disregard_used_this_month", period)
        )
        # A-1341.1 drops cents from the unit's adjusted income before subtraction.
        countable_income = where(
            used & ~spm_unit("tx_tanf_is_continuing_recipient", period),
            np.floor(np.round(countable_income.astype(np.float64), 3)),
            countable_income,
        )

        # Calculate benefit as payment standard minus countable income
        calculated_benefit = max_(payment_standard - countable_income, 0)
        capped_benefit = min_(calculated_benefit, payment_standard)

        # Apply minimum grant rule
        grant = max_(capped_benefit, p.minimum_grant)

        # Without reported months, tx_tanf_four_month_grant counts A-1425.3's
        # four paid months from January on and makes its own tests.
        return where(
            spm_unit("tx_tanf_four_month_deduction_applies", period),
            spm_unit("tx_tanf_four_month_grant", period),
            where(spm_unit("tx_tanf_eligible", period), grant, 0),
        )
