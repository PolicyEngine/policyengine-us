from policyengine_us.model_api import *


class tx_ccs(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Texas Child Care Services (CC) program benefit amount"
    definition_period = MONTH
    defined_for = "tx_ccs_eligible"
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=23"

    def formula(spm_unit, period, parameters):
        caps = spm_unit.members("tx_ccs_payment_rate", period)
        total_expense = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        capped_expense = min_(total_expense, spm_unit.sum(caps))

        # Apply each enrollment's cap when the family supplies individual charges.
        # Families reporting only a total use the combined Board cap.
        if has_input_for_period(
            spm_unit.simulation, "pre_subsidy_childcare_expenses", period.this_year
        ):
            charges = (
                spm_unit.members("pre_subsidy_childcare_expenses", period.this_year)
                / MONTHS_IN_YEAR
            )
            capped_expense = where(
                spm_unit.any(charges > 0),
                spm_unit.sum(min_(max_(charges, 0), caps)),
                capped_expense,
            )

        copay = spm_unit("tx_ccs_copay", period)
        return max_(capped_expense - copay, 0)
