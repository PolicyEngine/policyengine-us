from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.mn.dcyf.ccap.mn_ccap_family_member import (
    family_size,
)


def _annual_smi(spm_unit, year, parameters):
    # Keep the annual SMI input for families whose size has not changed.
    size = family_size(spm_unit, year)
    state = spm_unit.household("state_code_str", year)
    return where(
        size == spm_unit("spm_unit_size", year),
        spm_unit("hhs_smi", year),
        smi(size, state, year, parameters),
    )


def _whole_dollars(amount):
    # Round halves up. The inner rounding removes floating-point noise, so
    # that an exact half is not read as slightly less than a half.
    return np.floor(np.round(np.asarray(amount, dtype=float), 4) + 0.5)


def _smi_rate(spm_unit, period, parameters):
    p = parameters(period).gov.states.mn.dcyf.ccap.income.smi_rate
    enrolled = spm_unit("mn_ccap_enrolled", period)
    # Minnesota Family Investment Program (MFIP) families enter at 67% of
    # SMI; all other families enter at 47%. Diversionary Work Program (DWP)
    # families also entered at 67%, under Minn. Stat. 142G.90, until that
    # program was repealed on March 1, 2026.
    on_mfip_or_dwp = spm_unit("is_tanf_enrolled", period)
    entrance_rate = where(on_mfip_or_dwp, p.entrance_mfip, p.entrance_other)
    if period.start.year < 2025:
        return where(enrolled, p.exit_during_period, entrance_rate)
    renewing = spm_unit("mn_ccap_at_redetermination", period)
    enrolled_rate = where(renewing, p.entrance_mfip, p.exit_during_period)
    return where(enrolled, enrolled_rate, entrance_rate)


def _published_limit(size_adjusted_smi, rate):
    # Rounding the size-adjusted SMI to a whole dollar, and then the limit,
    # gives every limit that DHS-6413N and DHS-6413O publish.
    return _whole_dollars(_whole_dollars(size_adjusted_smi) * rate)


class mn_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Minnesota CCAP based on income"
    documentation = (
        "The monthly model applies the October 13, 2025 entry and renewal limits and "
        "the October 12, 2026 income limits for their full October months."
    )
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        # Minn. Stat. 142E.10, subd. 1 — financial eligibility (formerly
        # 119B.09); DHS-6413N and DHS-6413O entrance and exit limits.
        "https://www.revisor.mn.gov/statutes/cite/142E.10",
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6413N-ENG#page=5",
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6413O-ENG#page=5",
    )

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("mn_ccap_countable_income", period.this_year)
        annual_smi = _annual_smi(spm_unit, period.this_year, parameters)
        rate = _smi_rate(spm_unit, period, parameters)
        limit = annual_smi * rate
        if period.start.year == 2025:
            renewing = spm_unit("mn_ccap_enrolled", period) & spm_unit(
                "mn_ccap_at_redetermination", period
            )
            limit = where(renewing, _published_limit(annual_smi, rate), limit)
        return countable_income <= limit

    def formula_2025_10_01(spm_unit, period, parameters):
        countable_income = spm_unit("mn_ccap_countable_income", period.this_year)
        rate = _smi_rate(spm_unit, period, parameters)
        size = family_size(spm_unit, period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        current_smi = smi(size, state, period, parameters)
        annual_smi = _annual_smi(spm_unit, period.this_year, parameters)
        limit = where(
            spm_unit("mn_ccap_enrolled", period)
            & ~spm_unit("mn_ccap_at_redetermination", period),
            annual_smi * rate,
            _published_limit(current_smi, rate),
        )
        return countable_income <= limit

    def formula_2026_01_01(spm_unit, period, parameters):
        countable_income = spm_unit("mn_ccap_countable_income", period.this_year)
        annual_smi = _annual_smi(spm_unit, period.this_year, parameters)
        rate = _smi_rate(spm_unit, period, parameters)
        return countable_income <= _published_limit(annual_smi, rate)

    def formula_2026_10_01(spm_unit, period, parameters):
        countable_income = spm_unit("mn_ccap_countable_income", period.this_year)
        size = family_size(spm_unit, period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        current_smi = smi(size, state, period, parameters)
        rate = _smi_rate(spm_unit, period, parameters)
        return countable_income <= _published_limit(current_smi, rate)
