from policyengine_core.periods import instant
from policyengine_us.model_api import *


def nv_ccdp_person_net_income(person, year, parameters):
    sources = parameters(year).gov.states.nv.dwss.ccdp.income.countable_income.sources
    return add(person, year, sources) - person("child_support_expense", year)


def nv_ccdp_monthly_income(annual_income):
    # Group sums bypass Core's annual income variable. Use the same precision
    # and MS 316 rounding as nv_ccdp_monthly_countable_income for those sums.
    annual_income = np.asarray(annual_income, dtype=np.float32)
    monthly_income = max_(annual_income, 0) / MONTHS_IN_YEAR
    return np.floor(np.round(monthly_income, 2) + 0.5)


def nv_ccdp_ordinary_monthly_income(spm_unit, period, parameters):
    monthly_income = spm_unit("nv_ccdp_monthly_countable_income", period)
    person = spm_unit.members
    placed = person("nv_ccdp_protective_care_group", period) > 0
    if not np.any(placed):
        return monthly_income

    # MS 216.4.3.1 and 216.4.4.1 separate foster and CPS placements from
    # the traditional household. Deduct support and sum within each group
    # before flooring at zero and rounding the monthly budget.
    net_income = nv_ccdp_person_net_income(person, period.this_year, parameters)
    ordinary_income = spm_unit.sum(net_income * ~placed)
    return where(
        spm_unit.any(placed), nv_ccdp_monthly_income(ordinary_income), monthly_income
    )


def nv_ccdp_chart_limit(monthly_smi, share, ccdp):
    limit = monthly_smi * share
    # Only the October 2023 chart prints cents. Elsewhere round to tenths
    # of a cent first to remove floating-point noise without moving the
    # October 2025 intake limit for fifteen ($5,469.495) up to $5,470.
    if ccdp.chart_rounds_to_nearest_dollar:
        limit = np.floor(np.round(limit, 3) + 0.5)
    return limit


def nv_ccdp_income_limit(spm_unit, period, parameters, monthly_smi, project=False):
    gov = parameters(period).gov
    ccdp = gov.states.nv.dwss.ccdp
    # The FFY 2022-2024 plan and CC PT 07-23 set both limits at 85% of
    # SMI from July 2022 through September 2024 (MS 305). The October 2024
    # change to 41% at intake and 49% at renewal carries through CC PT 06-25
    # and the October 2026 transmittal.
    enrolled = spm_unit("nv_ccdp_enrolled", period)
    share = where(enrolled, ccdp.income.smi_renewal, ccdp.income.smi_intake)
    if period.start >= instant("2024-10-01"):
        # 45 CFR 98.21(a)(1)(ii) protects an open certificate up to 85%
        # of SMI between determinations, including for placement groups.
        open_certificate = spm_unit("nv_ccdp_in_certification_period", period)
        share = where(open_certificate, gov.hhs.ccdf.income_limit_smi, share)
    if project:
        share = spm_unit.project(share)
    return nv_ccdp_chart_limit(monthly_smi, share, ccdp)
