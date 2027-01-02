from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    applied_aca_ptc_by_month,
    monthly_values,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def subsidy_by_month(tax_unit, period):
    """Each coverage month's subsidy before take-up, starting in 2026."""
    income = max_(tax_unit("aca_magi", period), 0)
    ca_pct = tax_unit("ca_premium_subsidy_applicable_percentage", period)
    months = period.get_subperiods(MONTH)
    monthly_contribution = ca_pct * income / len(months)

    benchmark = np.stack([tax_unit("aca_ptc_slcsp", month) for month in months])
    enrolled = np.stack(
        [
            tax_unit("aca_ptc_coverage_family_premium_by_month", month)
            for month in months
        ]
    )
    federal_credit = applied_aca_ptc_by_month(tax_unit, period)
    if period.start.year < 2027:
        # The annual benchmark credit can exceed the credit for the months
        # actually covered. Keep reported awards and smaller annual awards.
        monthly = monthly_values(
            tax_unit, months, "aca_ptc_before_filing_gate_by_month"
        ).astype(np.float64)
        total = monthly.sum(axis=0)
        annual = tax_unit("aca_ptc", period)
        supplied = reported(tax_unit, "aca_ptc", period)
        if supplied.any() and not supplied.all():
            # Core fills unreported rows beside a reported award with zero.
            # Recover their own award and allocate any shortfall by credit.
            calculated = tax_unit("aca_ptc_before_filing_gate", period) * tax_unit(
                "files_return_for_aca_ptc", period
            )
            annual = where(supplied, annual, calculated)
            share = np.divide(annual, total, out=np.zeros_like(total), where=total > 0)
            federal_credit = where(supplied, federal_credit, monthly * share)
        federal_credit = where(supplied | (annual < total), federal_credit, monthly)

    # Both Program Designs (a) and (b) cap and floor each month.
    state_assistance = min_(enrolled, max_(0, benchmark - monthly_contribution))
    return max_(0, state_assistance - federal_credit)


class ca_premium_subsidy(Variable):
    value_type = float
    entity = TaxUnit
    label = "California Premium Subsidy"
    unit = USD
    definition_period = YEAR
    defined_for = "ca_premium_subsidy_eligible"
    reference = (
        # California state advance premium assistance subsidy topping up the
        # federal ACA premium tax credit. It reduces the enrollee's required
        # contribution toward the benchmark second lowest cost silver plan
        # from the federal residual to the lower California applicable
        # percentage, net of the federal advance premium tax credit, floored
        # at zero. From 2026 the family's enrolled premium caps each
        # month's assistance. FTB reconciliation, repayment caps,
        # the annual appropriation cap, and advance-payment mechanics are not
        # modeled. Take-up gating is applied downstream via
        # assigned_ca_premium_subsidy (parallel to assigned_aca_ptc).
        # PDF pages 1-2; (d)(5), the applicable second lowest cost silver
        # plan, is on page 2.
        "https://board.coveredca.com/meetings/2025/July%2028,%202025/CoveredCA_2026_Premium_Subsidy_Program_Design_Final.pdf#page=1",
        # PDF pages 1-2: the Final 2027 Program Design keeps the same formula
        # in (a) and (b) on page 1 and (d)(5) on page 2.
        "https://hbex.coveredca.com/data-research/Final-2027-California-Premium-Subsidy-Program-Design.pdf#page=1",
        "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(d)",
        # GC Title 25 Section 100805 authorizes the subsidy; Section 100810
        # sets the applicable percentage and eligibility.
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=100805.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=100810.",
    )

    def formula(tax_unit, period, parameters):
        # Clamp income to zero so a negative ACA MAGI cannot inflate the top-up
        # above the benchmark - APTC residual via the -pct*income term.
        income = max_(tax_unit("aca_magi", period), 0)
        # The benchmark for the coverage family (Program Design (d)(5) points
        # to 26 CFR 1.36B-3(f)); a MONTH variable that core sums over the
        # year here.
        slcsp = add(tax_unit, period, ["aca_ptc_slcsp"])
        aca_ptc = tax_unit("aca_ptc", period)
        ca_pct = tax_unit("ca_premium_subsidy_applicable_percentage", period)
        # Eligibility is enforced by defined_for = ca_premium_subsidy_eligible.
        return max_(0, slcsp - aca_ptc - ca_pct * income)

    def formula_2026(tax_unit, period, parameters):
        return subsidy_by_month(tax_unit, period).sum(axis=0)
