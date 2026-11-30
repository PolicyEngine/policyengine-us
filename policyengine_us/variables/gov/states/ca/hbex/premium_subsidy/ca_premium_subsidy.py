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
        # at zero. Before 2027, the benchmark SLCSP residual approximates
        # the enrolled-plan cap. FTB reconciliation, repayment caps,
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

    def formula_2027(tax_unit, period, parameters):
        income = max_(tax_unit("aca_magi", period), 0)
        ca_pct = tax_unit("ca_premium_subsidy_applicable_percentage", period)
        months = period.get_subperiods(MONTH)
        monthly_contribution = ca_pct * income / len(months)
        federal_contribution = (
            tax_unit("aca_required_contribution_percentage", period)
            * income
            / len(months)
        )

        simulation = tax_unit.simulation
        premium_name = "selected_marketplace_plan_premium_proxy"
        monthly_premium_name = "monthly_selected_marketplace_plan_premium_proxy"
        annual_premium = tax_unit(premium_name, period)
        annual_credit = tax_unit("aca_ptc", period)
        use_annual_premium = has_input_for_period(simulation, premium_name, period)
        benchmark = np.stack([tax_unit("aca_ptc_slcsp", month) for month in months])
        enrollment_premiums = []
        for month, monthly_benchmark in zip(months, benchmark):
            selected_premium = tax_unit(monthly_premium_name, month)
            if has_input_for_period(simulation, monthly_premium_name, month):
                premium = selected_premium
            elif use_annual_premium:
                premium = annual_premium / len(months)
            else:
                # Use the benchmark estimate when the plan proxy has no price.
                premium = where(
                    selected_premium > 0, selected_premium, monthly_benchmark
                )
            enrollment_premiums.append(max_(0, premium))
        enrollment_premiums = np.stack(enrollment_premiums)

        # 26 CFR 1.36B-3(d) and (g) determine the federal credit per month.
        federal_credit = min_(
            enrollment_premiums, max_(0, benchmark - federal_contribution)
        )
        if (
            has_input_for_period(simulation, "aca_ptc", period)
            or parameters(period).gov.abolitions.aca_ptc
            or simulation.get_holder("aca_ptc").variable.is_neutralized
        ):
            # Allocate a supplied annual credit using the estimated monthly
            # credits, or coverage-month premiums when the estimate is zero.
            weights = where(
                federal_credit.sum(axis=0) > 0,
                federal_credit,
                where(benchmark > 0, enrollment_premiums, 0),
            )
            total_weight = weights.sum(axis=0)
            federal_credit = np.divide(
                weights * max_(0, annual_credit),
                total_weight,
                out=np.zeros_like(weights),
                where=total_weight > 0,
            )

        # The Final 2027 Program Design (a) and (b) cap and floor each month.
        state_assistance = min_(
            enrollment_premiums, max_(0, benchmark - monthly_contribution)
        )
        return max_(0, state_assistance - federal_credit).sum(axis=0)
