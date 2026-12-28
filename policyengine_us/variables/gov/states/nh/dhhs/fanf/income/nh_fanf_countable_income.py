from policyengine_us.model_api import *


def fanf_amount(values):
    # Recover cent amounts before aggregating float32 person inputs. Only
    # use cents if they reproduce the stored value exactly, so monthly
    # shares of annual earnings can retain genuine fractions of a cent.
    wide = values.astype(np.float64)
    cents = np.round(wide, 2)
    return where(cents.astype(values.dtype) == values, cents, wide)


def fanf_income_sum(spm_unit, period, name):
    return spm_unit.sum(fanf_amount(spm_unit.members(name, period)))


def fanf_total_income(spm_unit, period, earned, *, deduct_support=False):
    unearned = fanf_income_sum(spm_unit, period, "nh_fanf_gross_unearned_income")
    total = earned + unearned
    if deduct_support:
        annual_support = fanf_income_sum(
            spm_unit, period.this_year, "child_support_expense"
        )
        total = max_(total - annual_support / MONTHS_IN_YEAR, 0)
    # Remove double-precision residue from the disregard and deductions
    # well below the precision of the float32 monthly sources. Supplied
    # countable totals bypass this calculation and retain their full value.
    return np.round(total, 10)


class nh_fanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire FANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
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

    def formula_2023_01_28(spm_unit, period, parameters):
        earned = spm_unit("nh_fanf_countable_earned_income", period)
        return fanf_total_income(spm_unit, period, earned, deduct_support=True)
