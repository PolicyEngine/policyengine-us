from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    coverage_month_credit_before_filing,
    used_coverage_month_credit,
)
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium import (
    coverage_family_selected_plan_premium,
)
from policyengine_us.variables.gov.aca.ptc.used_aca_ptc import (
    used_credit_for_marketplace_months,
)


def annual_credit_before_filing(tax_unit, period, parameters):
    # The benchmark and premiums of the coverage family (26 CFR
    # 1.36B-3(d)(1) and (f)), which leave out an enrollee who can be
    # claimed on another return.
    plan_cost = tax_unit("aca_ptc_slcsp", period)
    # Form 8962 line 3: "If the total is less than zero, enter -0-".
    income = max_(0, tax_unit("aca_magi", period))
    applicable_figure = tax_unit("aca_required_contribution_percentage", period)
    credit = max_(0, plan_cost - income * applicable_figure)
    enrolled_premium = max_(
        plan_cost,
        coverage_family_selected_plan_premium(
            tax_unit,
            period,
            parameters,
            use_enrollment_gate=False,
            include_active_price_response_draws=True,
        ),
    )
    minimum = tax_unit("aca_ptc_minimum_premium", period)
    return min_(credit, max_(0, enrolled_premium - minimum))


def annual_used_credit(tax_unit, period, parameters):
    return used_credit_for_marketplace_months(
        tax_unit,
        period,
        parameters,
        tax_unit("aca_ptc_minimum_premium", period),
    )


def create_aca_ptc_minimum_premium() -> Reform:
    class aca_ptc_minimum_premium(Variable):
        value_type = float
        entity = TaxUnit
        label = "ACA minimum premium for tax unit"
        unit = USD
        definition_period = YEAR
        documentation = (
            "The part of the tax unit's enrolled premiums the premium tax credit "
            "cannot cover: the monthly minimum times 12, once for a tax unit with "
            "any member eligible for the credit. The January 2026 CARE Act draft "
            "(section 5(a)(1)) reduces the monthly premiums in 26 U.S.C. "
            "36B(b)(2)(A), for the plans covering the taxpayer, spouse and "
            "dependents, by $5. Zero in years the reform is not in effect."
        )

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.aca.minimum_premium
            has_enrollee = add(tax_unit, period, ["is_aca_ptc_eligible"]) > 0
            return where(p.in_effect & has_enrollee, p.amount * MONTHS_IN_YEAR, 0)

    class aca_ptc_before_filing_gate(Variable):
        value_type = float
        entity = TaxUnit
        label = "ACA premium tax credit before the filing condition"
        unit = USD
        definition_period = YEAR
        reference = (
            "https://www.law.cornell.edu/uscode/text/26/36B#b",
            "https://www.govinfo.gov/content/pkg/CFR-2014-title26-vol1/pdf/CFR-2014-title26-vol1-sec1-36B-3.pdf#page=2",
        )
        documentation = (
            "The coverage family's benchmark premium (aca_ptc_slcsp) less the "
            "required contribution, but no more than the enrolled premium less "
            "the minimum premium. The enrolled premium is the coverage family's "
            "share of the selected plan's premium "
            "(aca_ptc_coverage_family_premium), or the benchmark premium when "
            "that is higher, since the credit is otherwise computed as if the "
            "tax unit enrolled in the benchmark plan; used_aca_ptc applies the "
            "cap for a cheaper selected plan. In California starting in 2027, "
            "each award uses the enrolled premium and minimum for its month."
        )
        defined_for = "is_aca_ptc_eligible"

        def formula(tax_unit, period, parameters):
            return 0

        def formula_2014(tax_unit, period, parameters):
            # Price the coverage family separately (26 CFR 1.36B-3(f)).
            plan_cost = tax_unit("aca_ptc_slcsp", period)
            income = max_(0, tax_unit("aca_magi", period))
            applicable_figure = tax_unit("aca_required_contribution_percentage", period)
            return max_(0, plan_cost - income * applicable_figure)

        def formula_2015(tax_unit, period, parameters):
            plan_cost = tax_unit("aca_ptc_slcsp", period)
            income = max_(0, tax_unit("aca_magi", period))
            applicable_figure = tax_unit("aca_required_contribution_percentage", period)
            credit = max_(0, plan_cost - income * applicable_figure)
            enrolled_premium = max_(
                plan_cost,
                coverage_family_selected_plan_premium(
                    tax_unit,
                    period,
                    parameters,
                    use_enrollment_gate=False,
                    include_active_price_response_draws=True,
                ),
            )
            minimum = tax_unit("aca_ptc_minimum_premium", period)
            return min_(credit, max_(0, enrolled_premium - minimum))

        def formula_2018(tax_unit, period, parameters):
            return annual_credit_before_filing(tax_unit, period, parameters)

        def formula_2027(tax_unit, period, parameters):
            return coverage_month_credit_before_filing(
                tax_unit, period, parameters, annual_credit_before_filing
            )

    class used_aca_ptc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Used ACA premium tax credit"
        unit = USD
        definition_period = YEAR
        documentation = (
            "The premium tax credit applied to the selected plan, up to the "
            "coverage family's share of its premium "
            "(aca_ptc_coverage_family_premium) less the minimum premium. "
            "For matched Marketplace months, subtract the minimum once per tax "
            "unit from each month's family premium, floored at zero, before "
            "limiting that month's credit. Otherwise prorate the annual minimum."
        )

        def formula(tax_unit, period, parameters):
            return annual_used_credit(tax_unit, period, parameters)

        def formula_2027(tax_unit, period, parameters):
            return used_coverage_month_credit(
                tax_unit, period, parameters, annual_used_credit
            )

    class reform(Reform):
        def apply(self):
            self.update_variable(aca_ptc_minimum_premium)
            self.update_variable(aca_ptc_before_filing_gate)
            self.update_variable(used_aca_ptc)

    return reform


def create_aca_ptc_minimum_premium_reform(parameters, period, bypass: bool = False):
    if bypass:
        return create_aca_ptc_minimum_premium()

    p = parameters.gov.contrib.aca.minimum_premium
    current_period = period_(period)

    # Check if reform is active within the lookahead window
    reform_active = False
    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_aca_ptc_minimum_premium()
    else:
        return None


aca_ptc_minimum_premium = create_aca_ptc_minimum_premium_reform(None, None, bypass=True)
