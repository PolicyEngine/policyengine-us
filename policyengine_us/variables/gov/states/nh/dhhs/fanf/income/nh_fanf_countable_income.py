from policyengine_us.model_api import *

# A yearly amount in cents is a whole number of these shares of a dollar a month.
SHARES_PER_DOLLAR = 100 * MONTHS_IN_YEAR
# How far 32-bit storage of the yearly and the monthly amount can move a share.
MAX_STORAGE_STEPS = 4


def fanf_amount(values):
    # Recover the monthly share of the yearly amount before parts are added up,
    # so that storage error can't move a family across the strict income limit
    # or the grant floor. This never rounds to monthly cents. An amount more
    # than a few storage steps from a share keeps its own value.
    wide = values.astype(np.float64)
    shares = np.round(wide * SHARES_PER_DOLLAR) / SHARES_PER_DOLLAR
    step = np.spacing(np.abs(values).astype(np.float32)).astype(np.float64)
    return where(np.abs(shares - wide) <= MAX_STORAGE_STEPS * step, shares, wide)


def fanf_income_sum(spm_unit, period, name):
    return spm_unit.sum(fanf_amount(spm_unit.members(name, period)))


def fanf_total_income(spm_unit, period, earned):
    unearned = fanf_income_sum(spm_unit, period, "tanf_gross_unearned_income")
    # Remove double-precision residue from the disregard and deductions
    # well below the precision of the float32 monthly sources. Supplied
    # countable totals bypass this calculation and retain their full value.
    return np.round(earned + unearned, 10)


class nh_fanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire FANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhhs.nh.gov/sr_htm/html/sr_97-03_dated_02_97.htm",
        "https://www.dhhs.nh.gov/fam_htm/newfam.htm",
    )
    defined_for = StateCode.NH

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve fractions through the strict income test and grant floor.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        earned = spm_unit("nh_fanf_countable_earned_income", period)
        return fanf_total_income(spm_unit, period, earned)
