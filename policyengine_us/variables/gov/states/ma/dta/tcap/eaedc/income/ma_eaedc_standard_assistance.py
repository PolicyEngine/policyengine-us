from policyengine_us.model_api import *


class ma_eaedc_standard_assistance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC standard assistance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=59",
        "https://www.mass.gov/lists/emergency-aid-to-the-elderly-disabled-and-children-eaedc-grant-calculation",
    )

    def formula(spm_unit, period, parameters):
        n = spm_unit("spm_unit_size", period)
        living_arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
        p1 = p.base[living_arrangement]
        pn = p.additional[living_arrangement]
        return p1 + pn * (n - 1)

    def formula_2025_04_01(spm_unit, period, parameters):
        living_arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        person = spm_unit.members
        member_count = spm_unit.sum(person("ma_eaedc_assistance_unit_member", period))
        person_count = spm_unit.nb_persons()
        spm_size = spm_unit("spm_unit_size", period)
        spm_size = where(spm_size > 0, spm_size, max_(person_count, 1))
        inferred_size = where(member_count < person_count, member_count, spm_size)
        reported_size = spm_unit("ma_eaedc_reported_assistance_unit_size", period)
        unit_size = max_(where(reported_size > 0, reported_size, inferred_size), 1)
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
        rows = p.published_rows
        last_row_size = rows.last_size[living_arrangement]
        row_size = clip(unit_size, 1, last_row_size).astype(int)
        row_amount = where(
            row_size == 1,
            p.base[living_arrangement],
            rows.amount[row_size][living_arrangement],
        )
        return row_amount + p.additional[living_arrangement] * (unit_size - row_size)
