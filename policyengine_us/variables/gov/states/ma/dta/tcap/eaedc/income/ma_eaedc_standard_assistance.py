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
        unit_size = _assistance_unit_size(
            spm_unit, period, parameters, living_arrangement
        )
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


def _assistance_unit_size(spm_unit, period, parameters, arrangement):
    size = spm_unit("spm_unit_size", period)
    reported_size = spm_unit("ma_eaedc_reported_assistance_unit_size", period)
    person = spm_unit.members
    marital_ids = person.marital_unit.reference_entity.members_entity_id
    lives_as_couple = (spm_unit.nb_persons() == 2) & (
        spm_unit.min(marital_ids) == spm_unit.max(marital_ids)
    )
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
    elderly = person("monthly_age", period) >= p.elderly
    disabled = person("is_disabled", period.this_year)
    # In arrangement A, infer a filing-only spouse for an elderly
    # applicant living with a younger, non-disabled spouse.
    filing_only_spouse = (
        (arrangement == arrangement.possible_values.A)
        & (size == 2)
        & lives_as_couple
        & spm_unit.any(elderly)
        & spm_unit.any(~elderly & ~disabled)
    )
    return where(reported_size > 0, reported_size, size - filing_only_spouse)
