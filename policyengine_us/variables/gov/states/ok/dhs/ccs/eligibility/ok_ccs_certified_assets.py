from policyengine_us.model_api import *
from policyengine_us.variables.household.assets.spm_unit_assets import spm_unit_assets


def certifications(spm_unit, period):
    """Yield certifications oldest first so each family's latest one wins."""
    for months_ago in reversed(range(MONTHS_IN_YEAR)):
        month = period.offset(-months_ago, MONTH)
        assets = spm_unit("ok_ccs_certified_assets", month)
        # Skip historical income and child lookups if nobody certified.
        if (assets >= 0).any():
            yield month, assets


class ok_ccs_certified_assets(spm_unit_assets):
    label = "Family assets certified for Oklahoma Child Care Subsidy"
    documentation = (
        "Enter the family's countable assets in the month of initial "
        "determination or renewal. Include cash, accounts, certificates of "
        "deposit, stocks, bonds, and other countable property. Exclude the "
        "primary home. Enter zero if the family certified no countable assets. "
        "Use -1 for a month without a certification. Supply the income and "
        "benefit status at approval even when it falls in a previous year, "
        "so the model can determine the family's original copayment. In the "
        "months after a recorded month, for up to 12 months, the family is held "
        "to the Appendix C-4 income limit and not to the lower limits to enter "
        "or renew (45 CFR 98.21(a)(1)). This applies only if the family "
        "passed the income, activity, asset and child tests in the recorded "
        "month, so supply its ages, work hours and other circumstances for "
        "that month too. From February 2027, two months in a row over the "
        "Appendix C-4 limit end this, and the family has to apply again (OAC "
        "340:40-3-1(a)(1)(B)). A family that passed gets the "
        "higher limit to renew if its next recorded month is 12 months later. "
        "ok_ccs_enrolled describes the exceptions."
    )
    definition_period = MONTH
    default_value = -1.0
    defined_for = StateCode.OK
    unit = USD
    quantity_type = STOCK
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2024-perms/24-40%20subsidy%20circulation.pdf#page=12",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-20.pdf",
    )

    def calculate_output(simulation, variable_name, period):
        # Use normal stock calculations without carrying the input forward.
        # Each recorded month marks an application or renewal.
        return simulation.calculate(variable_name, period)
