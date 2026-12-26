from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)


def grant_is_known_by_month(spm_unit, period, parameters):
    """Whether TANF cash is Arkansas's calculated grant, which goes by month.

    Where the entries fit another TEA family too, the grant can be wrong in some months,
    so its yearly amount and status count.
    """
    arkansas = spm_unit.household("state_code_str", period) == "AR"
    if not arkansas.any():
        return arkansas
    yearly_entries = {"tanf", "tanf_if_takes_up", "is_tanf_recipient_paid_or_withheld"}
    if _payment_decides(spm_unit, period.this_year, yearly_entries, parameters):
        return np.zeros_like(arkansas)
    return arkansas & ~spm_unit("ar_tea_family_is_unclear", period)


def tanf_cash_this_month(spm_unit, period, parameters):
    """Whether the unit receives TANF cash this month, by the yearly recipient status.

    The status is yearly, so a recipient counts in every month. Arkansas is the
    exception: its grant is calculated by month, and a family whose grant starts in
    March receives nothing in January. An amount entered for the year doesn't say
    which months it covers, so it counts in every month.
    """
    receives = spm_unit("is_tanf_recipient_paid_or_withheld", period.this_year)
    by_month = grant_is_known_by_month(spm_unit, period, parameters)
    if not by_month.any():
        return receives
    return receives & (~by_month | (spm_unit("ar_tea", period) > 0))


def tanf_income_this_month(spm_unit, period, parameters):
    """The TANF cash that counts as SNAP income this month.

    7 CFR 273.10(c)(2)(i) counts income "only in the month it is expected to be
    received, unless the income is averaged". A calculated Arkansas grant counts in the
    months that have it. Other TANF is yearly, so each month has a twelfth.
    """
    twelfth = add(spm_unit, period, ["tanf"])
    by_month = grant_is_known_by_month(spm_unit, period, parameters)
    if not by_month.any():
        return twelfth
    return where(by_month & (twelfth > 0), spm_unit("ar_tea", period), twelfth)
