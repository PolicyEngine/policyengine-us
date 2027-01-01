from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.copay.tx_ccs_board_copay import (
    ccs_children_in_care,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_care_in_month import (
    ccs_care_months,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_family_size import (
    ccs_monthly_smi,
)


class tx_ccs_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Texas Child Care Services (CCS) copayment"
    definition_period = MONTH
    reference = (
        "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=19",
        "https://www.twc.texas.gov/sites/default/files/ccel/docs/bcy2025-psoc-chart-twc.pdf",
    )
    defined_for = "tx_ccs_eligible"

    def formula(spm_unit, period, parameters):
        p_copay = parameters(period).gov.states.tx.twc.ccs.copay
        p = p_copay.rate

        income = max_(spm_unit("tx_ccs_countable_income", period), 0)
        smi = ccs_monthly_smi(spm_unit, period, parameters)
        smi_ratio = where(smi > 0, income / smi, 0)

        eligible_children = spm_unit.sum(ccs_children_in_care(spm_unit.members, period))

        # Derive linear formula constants from PSoC chart brackets.
        # First child rate is linear: base + slope * (smi_ratio - min_smi)
        fc = p.first_child
        min_smi = fc.thresholds[0]
        base_rate = fc.amounts[0]
        slope = (fc.amounts[1] - fc.amounts[0]) / (fc.thresholds[1] - fc.thresholds[0])

        raw_first_child_rate = where(
            smi_ratio < min_smi,
            0,
            base_rate + (smi_ratio - min_smi) * slope,
        )
        max_rate = p.maximum
        first_child_rate = min_(raw_first_child_rate, max_rate)

        # Additional child rate is linear: smi_ratio * factor
        factor = p.additional_child
        additional_children = max_(eligible_children - 1, 0)
        additional_child_rate = where(
            first_child_rate >= max_rate,
            0,
            smi_ratio * factor * additional_children,
        )

        # Total rate capped at maximum, then applied to income.
        total_rate = min_(first_child_rate + additional_child_rate, max_rate)
        statewide_copay = total_rate * income

        # Before TX3C, each Workforce Board set its own scale.
        region = spm_unit.household("tx_ccs_workforce_board_region", period)
        board_copay = spm_unit("tx_ccs_board_copay", period)
        share = where(p_copay.board.applies[region], board_copay, statewide_copay)
        # 40 TAC §809.19(a)(2)(B) limits increases to the latest assessment.
        # A new assessment can replace a lower fee when a child enters care.
        fee = "tx_ccs_fee_set_at_review"
        assessed = share
        for month in period.this_year.get_subperiods(MONTH)[: period.start.month]:
            entered = reported(spm_unit, fee, month)
            if np.any(entered):
                amount = spm_unit(fee, month)
                assessed = where(entered & (amount >= 0), amount, assessed)
        share = min_(share, assessed)
        # TWC waived the share of cost for every family in the spring of 2020.
        waived = p_copay.waived
        # 40 TAC §809.19(a)(3) exempts families experiencing homelessness
        # under either scale. Coverage is confirmed here from 2021.
        # Since October 1, 2026 the fee is zero for at most the first 90 days
        # (40 TAC §809.52, 51 TexReg 6563). A zero fee determined before that
        # date lasts until its 12-month period ends. The yearly is_homeless
        # can't say which months are free.
        if period.start.year >= 2027:
            # A previous month's waiver must not carry forward.
            waiver = "tx_ccs_homeless_fee_waived"
            if has_input_for_period(spm_unit.simulation, waiver, period):
                waived = waived | spm_unit(waiver, period)
        elif period.start.year >= 2021:
            waived = waived | spm_unit.household("is_homeless", period.this_year)
        # No care is authorized in a month without enrollment, so no fee is due.
        care = ccs_care_months(spm_unit, period.this_year)
        if care is not None:
            waived = waived | ~care[period.start.month - 1]
        return where(waived, 0, share)
