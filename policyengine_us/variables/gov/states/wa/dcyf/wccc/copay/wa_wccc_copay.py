from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_income_limit_comparison import (
    annual_income,
)
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_smi_limit import (
    annual_smi_limit,
    decimal_values,
    family_size,
)


class wa_wccc_prior_assessed_copay(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.WA
    default_value = -1
    unit = USD
    label = "Washington WCCC prior assessed monthly copayment"
    documentation = (
        "Enter the monthly fee already in effect before the raise for the same "
        "unexpired authorization, including zero. Leave blank or enter -1 if "
        "unknown. This ceiling applies from September 2026 and preserves lower "
        "fees and waivers. A fee entered for any month from September 2026 on, "
        "or for the year, also limits the later months of the same "
        "authorization, because the fee can't rise before reapplication. From "
        "October 2026, also indicate whether the pre-October authorization "
        "still applies. The "
        "ceiling does not cover authorizations starting in October 2026 or later."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0085"

    # Core carries an entry over to later months unless this method is defined.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)


def _limit_to_assessment(spm_unit, period, amount):
    # WAC 110-15-0085(4): a copay isn't increased during an eligibility
    # period. So a fee entered for any month since September 2026 is still
    # the limit in this one.
    month = period
    while (month.start.year, month.start.month) >= (2026, 9):
        prior = spm_unit("wa_wccc_prior_assessed_copay", month)
        amount = where(prior >= 0, min_(prior, amount), amount)
        month = month.offset(-1)
    return amount


class wa_wccc_copay(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington WCCC monthly copayment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0075",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0085",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.804",
        # ESSB 5752, section 7(1)-(2), printed pages 8-9.
        "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Session%20Laws/Senate/5752-S.SL.pdf",
        "https://lawfilesext.leg.wa.gov/law/wsr/2026/20/26-20-064.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.wccc.copay
        smi_fraction = spm_unit("wa_wccc_smi_fraction", period)
        amount = p.amount.calc(smi_fraction)
        waived = spm_unit("wa_wccc_copay_waived", period)
        return where(waived, 0, amount)

    def formula_2023_07_01(spm_unit, period, parameters):
        entered_share = spm_unit.simulation._get_recorded_input_array(
            "wa_wccc_smi_fraction", period
        )
        if entered_share is not None:
            income, annual_smi = decimal_values(entered_share), 1
        else:
            income = annual_income(spm_unit, period, parameters)
            annual_smi = annual_smi_limit(spm_unit, period, parameters, 1)
        amount = _copay_at(income, annual_smi, period, parameters)
        if (period.start.year, period.start.month) == (2026, 9):
            amount = _limit_to_assessment(spm_unit, period, amount)
        return where(spm_unit("wa_wccc_copay_waived", period), 0, amount)

    def formula_2026_10_01(spm_unit, period, parameters):
        # ESSB 5752 section 7(2) preserves the prior schedule and SMI
        # until reapplication. Enrollment alone can mean reapplication.
        protected = spm_unit("wa_wccc_authorized_before_october_2026", period)
        amount = _current_copay(spm_unit, period, parameters)
        if protected.any():
            kept = _kept_copay(spm_unit, period, parameters)
            amount = where(
                protected, _limit_to_assessment(spm_unit, period, kept), amount
            )
        return where(spm_unit("wa_wccc_copay_waived", period), 0, amount)

    def formula_2027_10_01(spm_unit, period, parameters):
        # All pre-October 2026 authorizations have run their 12 months.
        amount = _current_copay(spm_unit, period, parameters)
        return where(spm_unit("wa_wccc_copay_waived", period), 0, amount)


def _copay_at(income, annual_smi, instant, parameters, edge_included=False):
    # Through September 2026 each copay starts "above" its share of the median
    # income (RCW 43.216.804(1)), so a family at exactly 20, 36, 50 or 60 percent
    # pays the lower one. From October 2026 a family at exactly 25, 35, 45 or 55
    # percent pays the higher one. Compare yearly dollars, because a stored share
    # can land on either side. Ignore only binary64 arithmetic noise at equality.
    scale = parameters(instant).gov.states.wa.dcyf.wccc.copay.amount
    amount = np.zeros(len(income))
    for edge, copay in zip(scale.thresholds, scale.amounts):
        limit = annual_smi * edge
        at_edge = np.isclose(income, limit, rtol=8 * np.finfo(np.float64).eps, atol=0)
        reached = where(at_edge, edge_included, income > limit)
        amount = where((limit > 0) & reached, copay, amount)
    return amount


def _kept_copay(spm_unit, period, parameters):
    # WAC 110-15-0085(4): a copay isn't increased during an eligibility period.
    # So the family pays the lowest amount of the earlier schedule since
    # September 2026, against the median income of October 2025. A month without
    # countable income doesn't count, because nobody may have entered its year.
    lowest = None
    month = period
    while (month.start.year, month.start.month) >= (2026, 9):
        size = family_size(spm_unit, month)
        state = spm_unit.household("state_code_str", month.this_year)
        annual_smi = smi(size, state, "2025-10-01", parameters)
        income = annual_income(spm_unit, month, parameters)
        amount = _copay_at(income, annual_smi, "2026-09-01", parameters)
        if lowest is None:
            lowest = amount
        lowest = where(income > 0, min_(lowest, amount), lowest)
        month = month.offset(-1)
    return lowest


def _current_copay(spm_unit, period, parameters):
    entered_share = spm_unit.simulation._get_recorded_input_array(
        "wa_wccc_smi_fraction", period
    )
    if entered_share is None:
        income = annual_income(spm_unit, period, parameters)
        annual_smi = annual_smi_limit(spm_unit, period, parameters, 1)
        return _copay_at(income, annual_smi, period, parameters, edge_included=True)
    fraction = spm_unit("wa_wccc_smi_fraction", period)
    scale = parameters(period).gov.states.wa.dcyf.wccc.copay.amount.copy()
    # Compare like dtypes so an exact float32 share (e.g. 35%) equals
    # its threshold without rounding the share or applying a tolerance.
    # Some core versions join the thresholds as a list.
    scale.thresholds = np.asarray(scale.thresholds, dtype=fraction.dtype).tolist()
    return scale.calc(fraction)
