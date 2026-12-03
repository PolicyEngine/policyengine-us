from policyengine_core.periods import instant
from policyengine_us.model_api import *


def nv_ccdp_person_net_income(person, year, parameters):
    sources = parameters(year).gov.states.nv.dwss.ccdp.income.countable_income.sources
    return add(person, year, sources) - person("child_support_expense", year)


def nv_ccdp_monthly_income(annual_income):
    # MS 316 rounds the monthly budget to the nearest dollar, with halves up.
    return np.floor(max_(annual_income, 0) / MONTHS_IN_YEAR + 0.5)


def nv_ccdp_ordinary_annual_income(spm_unit, period, parameters):
    year = period.this_year
    annual_income = spm_unit("nv_ccdp_countable_income", year)
    person = spm_unit.members
    placed = person("nv_ccdp_protective_care_group", period) > 0
    if not np.any(placed):
        return annual_income
    ordinary_income = spm_unit.sum(
        nv_ccdp_person_net_income(person, year, parameters) * ~placed
    )
    return where(spm_unit.any(placed), ordinary_income, annual_income)


def nv_ccdp_income_limit(spm_unit, period, parameters, monthly_smi, project=False):
    p = parameters(period).gov
    maximum = p.hhs.ccdf.income_limit_smi
    if period.start < instant("2024-10-01"):
        # MS 305 applied the 85% maximum at application before October 2024.
        return monthly_smi * maximum

    enrolled = spm_unit("nv_ccdp_enrolled", period)
    open_certificate = spm_unit("nv_ccdp_in_certification_period", period)
    rate = where(
        open_certificate,
        maximum,
        where(
            enrolled,
            p.states.nv.dwss.ccdp.income.smi_renewal,
            p.states.nv.dwss.ccdp.income.smi_intake,
        ),
    )
    limit = monthly_smi * (spm_unit.project(rate) if project else rate)
    # The 2025 and subsequent charts publish whole-dollar limits.
    if period.start >= instant("2025-10-01"):
        return np.floor(limit + 0.5)
    return limit
