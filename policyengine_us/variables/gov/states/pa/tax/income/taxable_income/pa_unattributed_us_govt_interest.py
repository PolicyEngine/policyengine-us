from policyengine_us.model_api import StateCode, TaxUnit, USD, Variable, YEAR, max_


def interest_limits(tax_unit, period):
    """Return the unit excess, each member's room and the maximum non-Treasury part."""
    person = tax_unit.members
    total = tax_unit("us_govt_interest", period)
    reported = person("us_govt_interest_person", period)
    # Include dependents and compare at the precision of the stored unit total.
    excess = max_(0, total - tax_unit.sum(reported).astype(total.dtype))
    room = max_(0, person("taxable_interest_income", period) - reported)
    # Even if all remaining non-Treasury interest belonged to one member
    # or group, any room they have above this limit must be Treasury interest.
    non_treasury = max_(0, tax_unit.sum(room) - excess)
    return excess, room, non_treasury


class pa_unattributed_us_govt_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania unattributed interest on U.S. obligations"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    documentation = (
        "U.S. government interest reported only for the tax unit, less any "
        "amount that must belong to dependents. PA-40 line 9 excludes this "
        "amount and Schedule SP line 2 adds it back. The forgiveness share "
        "separately accounts for interest traceable to each spouse."
    )
    reference = (
        # 2025 PA-40 instructions: a dependent files their own return.
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=4",
        # Schedule SP line 2 counts interest on U.S. obligations.
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40sp.pdf",
    )

    def formula(tax_unit, period, parameters):
        excess, room, non_treasury = interest_limits(tax_unit, period)
        dependent = tax_unit.members("is_tax_unit_dependent", period)
        # Dependents can own interest collectively even if no particular
        # dependent can be identified. Keep any ambiguous excess on the return.
        dependent_room = tax_unit.sum(room * dependent)
        dependent_interest = max_(0, dependent_room - non_treasury)
        return max_(0, excess - dependent_interest)
