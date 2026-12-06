from policyengine_us.model_api import *


class mi_fip_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Michigan FIP payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/RF/Public/RFT/210.pdf",
        "https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Inside-MDHHS/Reports-and-Statistics---Human-Services/State-Plans-and-Federal-Regulations/TANF_State_Plan_2023.pdf",
        # PDF pages 2-3
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/515.pdf#page=2",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.payment_standard
        size = spm_unit("spm_unit_size", period)
        return _payment_standard(size, p, p.base)

    def formula_2017(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.payment_standard
        size = spm_unit("mi_fip_certified_group_size", period)
        person = spm_unit.members
        dependent_child = person(
            "mi_fip_meets_dependent_child_age_limit", period.this_year
        )
        receives_ssi = person("ssi", period) > 0
        # BEM 515 p. 2 gives a grantee disqualified for immigration status
        # the eligible-grantee rate even though they are outside the certified group.
        has_adult_grantee = spm_unit.any(~dependent_child & ~receives_ssi)
        standard = where(
            has_adult_grantee,
            _payment_standard(size, p, p.base),
            _payment_standard(size, p, p.ineligible_grantee),
        )
        return where(size > 0, standard, 0)


def _payment_standard(size, p, schedule):
    capped_size = min_(size, p.max_household_size)
    additional_persons = max_(size - p.max_household_size, 0)
    return schedule.calc(capped_size) + additional_persons * p.additional
