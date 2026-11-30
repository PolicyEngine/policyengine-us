from policyengine_us.model_api import *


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
        # at zero. The statutory cap at the enrolled-plan premiums is
        # approximated by the benchmark SLCSP residual, matching the federal
        # PTC and New Mexico conventions. FTB reconciliation, repayment caps,
        # the annual appropriation cap, and advance-payment mechanics are not
        # modeled. Take-up gating is applied downstream via
        # assigned_ca_premium_subsidy (parallel to assigned_aca_ptc).
        # PDF pages 1-2; (d)(5), the applicable second lowest cost silver
        # plan, is on page 2.
        "https://board.coveredca.com/meetings/2025/July%2028,%202025/CoveredCA_2026_Premium_Subsidy_Program_Design_Final.pdf#page=1",
        # PDF pages 1-2: the Final 2027 Program Design keeps the same formula
        # in (a) and (b) on page 1 and (d)(5) on page 2.
        "https://hbex.coveredca.com/data-research/Final-2027-California-Premium-Subsidy-Program-Design.pdf#page=1",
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

    def formula_2027(tax_unit, period, parameters):
        income = max_(tax_unit("aca_magi", period), 0)
        ca_pct = tax_unit("ca_premium_subsidy_applicable_percentage", period)
        months = period.get_subperiods(MONTH)
        monthly_contribution = ca_pct * income / len(months)
        # Program Design (a) and (b)(1)(B) floor each coverage month's
        # benchmark less the monthly contribution at zero.
        benchmark_after_contribution = sum(
            max_(0, tax_unit("aca_ptc_slcsp", month) - monthly_contribution)
            for month in months
        )
        aca_ptc = tax_unit("aca_ptc", period)
        return max_(0, benchmark_after_contribution - aca_ptc)
