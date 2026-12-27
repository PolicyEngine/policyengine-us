from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from policyengine_us.variables.gov.aca.eligibility.is_aca_coverage_family_member import (
    pays_premium_in_ptc_coverage_family,
)


def create_aca_ptc_additional_bracket() -> Reform:
    class aca_required_contribution_percentage(Variable):
        """
        ACA Premium Tax Credit phase-out rate with linear bracket extension.

        This reform extends premium subsidies beyond the standard 400% FPL cliff
        using a linear formula. Above the transition threshold (typically 300% FPL),
        the contribution percentage increases linearly based on the increment rate
        (typically 4 percentage points per 100% FPL).

        The reform creates a more gradual phase-out of subsidies, reducing the
        cliff effect where households just above 400% FPL lose all subsidies.

        Related issue: https://github.com/PolicyEngine/policyengine-us/issues/6629
        """

        value_type = float
        entity = TaxUnit
        label = "ACA PTC phase-out rate with additional bracket (i.e., IRS Form 8962 'applicable figure')"
        unit = "/1"
        definition_period = YEAR
        reference = [
            "26 U.S. Code § 36B(b)(3)(A) - Refundable credit for coverage under a qualified health plan",
            "https://www.law.cornell.edu/uscode/text/26/36B#b_3_A",
        ]

        def formula(tax_unit, period, parameters):
            magi_frac = tax_unit("aca_magi_fraction", period)
            p = parameters(period).gov.contrib.aca.ptc_additional_bracket.brackets
            return np.interp(magi_frac, p.thresholds, p.amounts)

    class is_aca_ptc_eligible(Variable):
        """
        Extended ACA PTC eligibility beyond 400% FPL.
        """

        value_type = bool
        entity = Person
        label = "Person is eligible for ACA premium tax credit and pays ACA premium"
        definition_period = YEAR

        def formula(person, period, parameters):
            # Reuse baseline status, coverage, and premium-paying eligibility
            # so that all minimum-essential-coverage exclusions encoded in
            # gov.aca.ineligible_coverage (Basic Health Program, Oregon
            # Healthier Oregon, VA/CHAMPVA/TRICARE, Medicaid work-requirement,
            # etc.) continue to block the reform; an Exchange's determination
            # lifts the Medicaid, CHIP and Basic Health Program bars as in
            # baseline (26 CFR 1.36B-2(c)(2)(v)); and married-filing-separately
            # remains ineligible.
            fstatus = person.tax_unit("filing_status", period)
            separate = fstatus == fstatus.possible_values.SEPARATE

            # Override only income eligibility to use the reform's bracket,
            # preserving the baseline below-FPL exceptions (26 CFR
            # 1.36B-2(b)(5) and (b)(6)).
            p = parameters(period).gov.contrib.aca.ptc_additional_bracket
            magi_frac = person.tax_unit("aca_magi_fraction", period)
            standard_income_eligible = p.income_eligibility.calc(magi_frac)
            below_fpl_exception = person.tax_unit("aca_ptc_below_fpl_exception", period)
            is_income_eligible = standard_income_eligible | below_fpl_exception

            # The reform leaves 26 U.S.C. 36B(c)(1)(D) in place: someone
            # another taxpayer can claim is outside the tax family.
            tax_family_member = person("is_aca_tax_family_member", period)

            # It also leaves 26 U.S.C. 36B(e) in place: a supplied
            # pays_aca_premium does not lift the status test.
            immigration_eligible = person(
                "is_aca_ptc_immigration_status_eligible", period
            )

            return (
                pays_premium_in_ptc_coverage_family(person, period, parameters)
                & tax_family_member
                & immigration_eligible
                & ~separate
                & is_income_eligible
            )

    class reform(Reform):
        def apply(self):
            self.update_variable(aca_required_contribution_percentage)
            self.update_variable(is_aca_ptc_eligible)

    return reform


def create_aca_ptc_additional_bracket_reform(parameters, period, bypass: bool = False):
    if bypass:
        return create_aca_ptc_additional_bracket()

    p = parameters.gov.contrib.aca.ptc_additional_bracket
    current_period = period_(period)

    # Check if reform is active within the lookahead window
    # This allows the reform to be selected in the web app interface
    # even if it's scheduled to start in a future year
    reform_active = False
    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_aca_ptc_additional_bracket()
    else:
        return None


aca_ptc_additional_bracket = create_aca_ptc_additional_bracket_reform(
    None, None, bypass=True
)
