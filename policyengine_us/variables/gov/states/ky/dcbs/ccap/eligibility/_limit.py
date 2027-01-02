"""Kentucky CCAP income schedule and comparison in whole cents."""

import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR, where
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import (
    care_family_size,
    family_total,
)


def income_limit(spm_unit, period, parameters):
    p = parameters(period).gov.states.ky.dcbs.ccap.income
    size = np.maximum(care_family_size(spm_unit, period), 2)
    # HB 7 and DCC-113 end at eight. MS 2505 lists through fifteen
    # from October 2026. The increment starts after the final row.
    table = p.smi_limit
    last = int(table.max_table_size)
    base = table.main[np.minimum(size, last).astype(int)]
    smi = base + np.maximum(size - last, 0) * table.additional
    # Section 8(1), in effect from May 31, 2019: 160 percent of the guideline
    # at intake and 200 percent at renewal, through December 31, 2021. A blank
    # is_enrolled_in_ccdf doesn't show a new family, so the higher share holds
    # for everybody. The guideline of the year itself is the highest reading.
    if p.continuing_fpg_rate:
        year = period.this_year
        group = spm_unit.household("state_group_str", year)
        guideline = fpg(size, group, year, parameters)
        # Keep the annual limit intact when a twelfth has fractional cents.
        return guideline * p.continuing_fpg_rate
    # Former section 8(1)(a)-(b) used last year's guideline only for
    # initial determinations from January through June 2022.
    if not p.initial_fpg_rate:
        return smi

    year = period.this_year
    group = spm_unit.household("state_group_str", year)
    guideline = fpg(size, group, year, parameters, year_lag=1)
    intake = np.round(guideline * p.initial_fpg_rate / MONTHS_IN_YEAR)
    person = spm_unit.members
    enrolled = person("is_enrolled_in_ccdf", year)
    member = person("ky_ccap_is_family_member", period)
    renewal = family_total(spm_unit, period, member & enrolled) > 0
    return where(renewal, smi, intake)


def cents(amount):
    return np.rint(np.asarray(amount, dtype=np.float64) * 100).astype(np.int64)
