import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR


def reaches_qi_band(income, guideline, rate):
    # 42 CFR 435.124(b) and 435.125(b) put equality in QI. Compare
    # annual cents so a fraction of a monthly cent survives the test.
    annual = income.astype(np.float64) * MONTHS_IN_YEAR
    threshold = guideline.astype(np.float64) * MONTHS_IN_YEAR * rate
    return np.rint(annual * 100) >= np.rint(threshold * 100)
