from policyengine_us.model_api import *


class oh_owf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio OWF payment standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = "https://web.archive.org/web/20240806164713/https://emanuals.jfs.ohio.gov/CashFoodAssist/CAM/ACT/"

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        size = max_(
            size
            - spm_unit.sum(
                ~spm_unit.members("oh_owf_in_assistance_group", period)
            ).astype(int),
            0,
        )
        p = parameters(period).gov.states.oh.odjfs.owf.payment_standard

        # Use table lookup for groups up to max_size, increment for larger groups
        max_size = p.max_group_size
        table_size = min_(max_(size, 1), max_size)
        additional_person = max_(size - max_size, 0)
        additional_amount = additional_person * p.additional_person

        # Through 2024, apply cumulative COLAs to 2017 base amounts.
        # ACT 295 (2025) and ACT 297 (2026) amounts use a multiplier of 1.
        pre_cola_amount = p.amounts[table_size] + additional_amount

        return where(size > 0, pre_cola_amount * p.cola_multiplier, 0)
