from policyengine_us.model_api import *


class ny_itemized_deductions_max(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY itemized deductions before reduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/615",
        "https://www.tax.ny.gov/pit/file/itemized-deductions.htm",
    )
    defined_for = StateCode.NY
    documentation = """
    NY Tax Law § 615 requires itemized deductions to be computed using
    federal rules as they existed immediately prior to the enactment of
    Public Law 115-97 (TCJA). This means:
    - No SALT cap ($10,000 limit does not apply)
    - State/local income taxes are NOT deductible (only sales + property)
    - Medical expenses deductible above 10% of AGI (not the 7.5% floor)
    - Miscellaneous deductions still allowed with 2% AGI floor
    - Casualty losses not limited to federally declared disasters
    - Gambling losses up to winnings, without the 90% limit from 2026
    - Mortgage interest under the pre-TCJA acquisition and home equity
      debt limits (ny_interest_deduction)
    - NY-specific college tuition deduction addition per § 615(d)
    """
    adds = [
        # New York follows current federal rules with its own recipient exception.
        "ny_charitable_deduction",
        # Federal interest components with NY's pre-TCJA mortgage interest
        "ny_interest_deduction",
        # NY-specific pre-TCJA versions
        "ny_medical_expense_deduction",
        "ny_salt_deduction",
        "ny_misc_deduction",
        "ny_casualty_loss_deduction",
        "ny_wagering_losses_deduction",
        # NY-specific addition per Tax Law § 615(d)
        "ny_college_tuition_deduction",
    ]

    # IT-196-I (2021), page 2: New York did not adopt the extension
    # of the mortgage-insurance deduction beyond 2020.
    subtracts = (
        "gov.states.ny.tax.income.deductions.itemized.disallowed_interest_components"
    )
