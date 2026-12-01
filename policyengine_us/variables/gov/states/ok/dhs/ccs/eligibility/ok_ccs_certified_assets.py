from policyengine_us.model_api import *
from policyengine_us.variables.household.assets.spm_unit_assets import spm_unit_assets


class ok_ccs_certified_assets(spm_unit_assets):
    label = "Family assets certified for Oklahoma Child Care Subsidy"
    documentation = (
        "Enter the family's countable assets in the month of initial "
        "determination or renewal. Include cash, accounts, certificates of "
        "deposit, stocks, bonds, and other countable property. Exclude the "
        "primary home. Enter zero if the family certified no countable assets. "
        "Use -1 for a month without a certification."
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
        # Eligibility looks up the date of each recorded certification.
        return simulation.calculate(variable_name, period)
