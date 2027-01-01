from policyengine_us.model_api import *


class tanf_non_cash_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "TANF non-cash unit size"
    definition_period = MONTH
    documentation = (
        "Number of people whose poverty guideline sets the gross income limit "
        "for the TANF non-cash benefit conferring SNAP broad-based categorical "
        "eligibility: the SNAP unit, and in some states its ineligible members too"
    )
    reference = (
        # Oregon: "the number in the filing group".
        "https://ch461rules.odhs.oregon.gov/rules/461-135-0505.pdf#page=3",
        # Oregon: an ineligible student isn't in the filing group.
        "https://ch461rules.odhs.oregon.gov/rules/461-110-0370.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.hhs.tanf.non_cash.income_limit
        state = spm_unit.household("state_code_str", period)
        return where(
            np.isin(state, p.whole_filing_group_states),
            snap_filing_group_size(spm_unit, period),
            spm_unit("snap_unit_size", period),
        )


def snap_filing_group_size(spm_unit, period):
    """Number of people in the SNAP household, with the members who can't get SNAP.

    Omit ineligible students and institution residents (7 CFR 273.11(d)). A larger
    SNAP unit can only be one that was entered directly, and it stays as entered.
    """
    size = spm_unit("spm_unit_size", period.this_year)
    nonmembers = add(spm_unit, period, ["is_snap_nonhousehold_member"])
    return max_(size - nonmembers, spm_unit("snap_unit_size", period))
