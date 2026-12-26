from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)


def tanf_cash_this_month(spm_unit, period, parameters):
    """Whether the unit receives TANF cash this month, by the yearly recipient status.

    The status is yearly, so a recipient counts in every month. Arkansas is the
    exception: its grant is calculated by month, and a family whose grant starts in
    March receives nothing in January. An amount entered for the year doesn't say
    which months it covers, so it counts in every month.
    """
    year = period.this_year
    receives = spm_unit("is_tanf_recipient_paid_or_withheld", year)
    arkansas = spm_unit.household("state_code_str", period) == "AR"
    yearly_entries = {"tanf", "tanf_if_takes_up", "is_tanf_recipient_paid_or_withheld"}
    if not arkansas.any() or _payment_decides(
        spm_unit, year, yearly_entries, parameters
    ):
        return receives
    return receives & (~arkansas | (spm_unit("ar_tea", period) > 0))
