from policyengine_us.model_api import *

FILING_INCENTIVES = ["eitc", "refundable_ctc"]


class eligible_for_refundable_credits(Variable):
    value_type = bool
    entity = TaxUnit
    label = "eligible for refundable tax credits"
    documentation = """
    Whether this tax unit is eligible for any refundable federal tax credits
    (EITC, refundable CTC, etc.) that would create an incentive to file even
    if not legally required.

    From 2026 the credits can't be refunded to a filer without a qualified
    immigration status, only used against tax. Someone who owes income tax is
    normally above the filing threshold, so for these filers only
    self-employment tax makes the credits a reason to file here.

    A reform can replace these credits with its own and take them off the list
    of refundable credits. The amount of the old credit then still stands in
    for the new one, whatever the filer's status.
    """
    definition_period = YEAR
    reference = "https://public-inspection.federalregister.gov/2026-26208.pdf#page=77"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.credits
        restricted = [
            credit
            for credit in FILING_INCENTIVES
            if credit in p.refund_requires_qualified_status and credit in p.refundable
        ]
        unrestricted = [
            credit for credit in FILING_INCENTIVES if credit not in restricted
        ]
        # Reading the denied amount itself would make Medicaid and marketplace
        # subsidies, which depend on filing, depend on the whole income tax.
        can_use_credits = tax_unit(
            "filer_can_be_refunded_restricted_credits", period
        ) | (tax_unit("self_employment_tax_against_restricted_credits", period) > 0)
        return (add(tax_unit, period, unrestricted) > 0) | (
            (add(tax_unit, period, restricted) > 0) & can_use_credits
        )
