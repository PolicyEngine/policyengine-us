from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_ssi_income_deduction,
)
from policyengine_us.variables.gov.states.wa.dshs.wa_cash_grant_helpers import (
    get_wa_countable_income,
    get_wa_issued_grant,
    get_wa_unrounded_grant,
)


def _countable_income(spm_unit, period, parameters):
    """Income to take off the standard for the whole unit.

    When a spouse can't get RCA, WAC 388-450-0105(3) and 388-450-0130(3) first
    take off that income the difference between the standard for both and the
    standard for those who get RCA. The rest reduces the smaller standard. That
    is the larger standard less the income, or less the difference if it is more.
    """
    countable_income = get_wa_countable_income(
        spm_unit,
        period,
        parameters,
        "wa_tanf_countable_income",
        "wa_tanf_student_earnings_exempt",
    )
    p = parameters(period).gov.states.wa.dshs.tanf
    standard = p.payment_standard.amount
    size = spm_unit("spm_unit_size", period.this_year)
    recipients = add(spm_unit, period, ["wa_rca_recipient"]).astype(int)
    others_share = (
        standard[clip(size, 1, p.maximum_family_size)]
        - standard[clip(recipients, 1, p.maximum_family_size)]
    )
    # wa_tanf_payment_standard leaves out everybody with SSI. others_share already
    # takes off the people who don't get RCA, so add that difference back.
    return max_(countable_income, others_share) - get_wa_ssi_income_deduction(
        spm_unit, period, parameters
    )


class wa_rca(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington Refugee Cash Assistance"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-466-0120",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0105",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0130",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-412-0005",
        # RCA pays TANF's levels by the size of the assistance unit.
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-E/section-400.66",
    )
    defined_for = "wa_rca_eligible"

    def formula(spm_unit, period, parameters):
        countable_income = _countable_income(spm_unit, period, parameters)
        return get_wa_unrounded_grant(spm_unit, period, countable_income)

    def formula_1998_09_01(spm_unit, period, parameters):
        countable_income = _countable_income(spm_unit, period, parameters)
        return get_wa_issued_grant(spm_unit, period, parameters, countable_income)
