from policyengine_us.model_api import *


class oh_owf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio OWF payment standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-10",  # (B), (E)(1)
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5101/1/23/5101$1-23-10_20210401.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        return _payment_standard(size, period, parameters)

    def formula_2021_04_01(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        meets_citizenship_requirement = spm_unit.members(
            "oh_owf_immigration_status_eligible", period
        )
        excluded_members = spm_unit.sum(~meets_citizenship_requirement).astype(int)
        assistance_group_size = size - excluded_members

        # The payment table starts at one person.
        standard = _payment_standard(max_(assistance_group_size, 1), period, parameters)
        has_eligible_member = spm_unit.any(meets_citizenship_requirement)
        return where(has_eligible_member & (assistance_group_size > 0), standard, 0)


def _payment_standard(size, period, parameters):
    p = parameters(period).gov.states.oh.odjfs.owf.payment_standard

    # Use table lookup for groups up to max_size, increment for larger groups
    max_size = p.max_group_size
    table_size = min_(size, max_size)
    additional_person = max_(size - max_size, 0)
    additional_amount = additional_person * p.additional_person

    # Earlier schedules apply cumulative COLAs to 2017 base amounts;
    # the 2026 published nominal amounts use a multiplier of 1.
    pre_cola_amount = p.amounts[table_size] + additional_amount

    return pre_cola_amount * p.cola_multiplier
