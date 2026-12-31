from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import temporary_override_branch
from policyengine_us.variables.gov.aca.eligibility.is_aca_tax_family_member import (
    claimed_in_other_tax_unit,
)
from policyengine_us.variables.gov.aca.ptc.marketplace_share_of_year_outside_family_medicaid import (
    share_outside_family_medicaid,
)


class basic_health_program(Variable):
    value_type = float
    entity = TaxUnit
    label = "Basic Health Program payment outside family Medicaid months"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib12102025.pdf#page=4",
        # From 2027: who counts in the payment (page 2) and the income
        # reconciliation factor (page 3). PDF pages 2-3
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib092326.pdf#page=2",
    )
    defined_for = "basic_health_program_tax_unit_enrolled"
    documentation = (
        "Equal family Medicaid counts among enrollees reduce payment to the remaining months. Different counts retain the annual payment. "
        "Initial BHP payment proxy using the 2026 CMS federal funding "
        "methodology: the adjusted reference premium minus the household "
        "contribution amount, multiplied by the income reconciliation factor "
        "and 95 percent federal payment rate. The CSR component is currently "
        "modeled as zero because CMS assigns the CSR payment portion a zero "
        "value while there is no available CSR appropriation. The CMS "
        "methodology averages the PTC component over one-percentage-point FPL "
        "increments within each rate-cell income band; this proxy instead uses "
        "the household's own MAGI and applicable contribution percentage, "
        "mirroring how aca_ptc is computed. "
        "The reference premium counts only enrollees who meet the premium tax "
        "credit's immigration status test, so from 2027 an enrollee who is "
        "lawfully present but not an 'eligible alien' (26 U.S.C. "
        "36B(e)(2)(B)) stays enrolled and brings no federal payment."
    )

    def formula(tax_unit, period, parameters):
        return 0

    def formula_2026(tax_unit, period, parameters):
        p = parameters(period).gov.hhs.basic_health_program.payment
        ptc_income_eligible, contribution = payment_income(tax_unit, period)
        # The adjusted reference premium is a MONTH variable; reading it from
        # this YEAR formula sums the twelve monthly values into an annual
        # figure, matching the annual aca_magi contribution below (the same
        # pattern aca_ptc uses to annualize the monthly slcsp).
        adjusted_reference_premium = tax_unit(
            "basic_health_program_adjusted_reference_premium", period
        )
        ptc_component = where(
            ptc_income_eligible,
            max_(0, adjusted_reference_premium - contribution),
            0,
        )
        share = share_outside_family_medicaid(
            tax_unit, period, "basic_health_program_enrolled"
        )
        return (
            ptc_component
            * p.income_reconciliation_factor
            * p.federal_payment_rate
            * share
        )


def payment_income(tax_unit, period):
    """Keep the payment proxy on the original return's income and family size."""

    def income_test_and_contribution(unit):
        eligible = unit("aca_ptc_income_eligible", period)
        contribution = unit("aca_magi", period) * unit(
            "aca_required_contribution_percentage", period
        )
        return eligible, contribution

    person = tax_unit.members
    linked = claimed_in_other_tax_unit(person, period)
    if not linked.any():
        return income_test_and_contribution(tax_unit)

    # Only the payment's ACA inputs use the return without external claims.
    # Enrollment and the reference premium still use the actual household.
    # A linked filer counts on their own return again, and no return counts
    # people from other tax units. The links of listed people stay, so that a
    # listed dependent claimed elsewhere is out of the listing return here too.
    claims = person("medicaid_claiming_tax_unit_id", period)
    linked_filer = linked & person("is_aca_filer", period)
    with temporary_override_branch(
        tax_unit.simulation,
        "basic_health_program_payment",
        period,
        {
            "medicaid_claiming_tax_unit_id": where(linked_filer, 0, claims),
            "aca_dependents_in_other_tax_units": np.zeros(tax_unit.count, dtype=int),
        },
    ) as branch:
        return income_test_and_contribution(branch.populations["tax_unit"])
