from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import has_eitc_qualifying_child


class me_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maine EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.mainelegislature.org/legis/statutes/36/title36sec5219-S.html",
        # 2024 Form 1040 instructions, line 27: a filer with a qualifying child
        # attaches Schedule EIC "even if that child doesn't have a valid SSN".
        "https://www.irs.gov/pub/irs-prior/i1040gi--2024.pdf#page=38",
    )
    defined_for = StateCode.ME

    def formula(tax_unit, period, parameters):
        # 36 M.R.S. § 5219-S(5)-(6): childless filers aged 18-24 who fail the
        # federal age test qualify on age grounds. The pro forma is zero
        # outside that cohort. Take the larger amount so the two credits
        # never stack. From 2021, § 5219-S(7) accepts an ITIN or SSN issued by
        # the return due date for the filer, spouse and children when the
        # filer files federally.
        federal_eitc = max_(
            tax_unit("me_federal_eitc_without_ssn_requirement", period),
            tax_unit("me_pro_forma_childless_eitc", period),
        )
        # § 5219-S(1-A) sets the rate by whether the filer has a qualifying
        # child, which IRC 32(c)(3)(A) defines. One with no accepted
        # identification number still counts here: IRC 32(c)(3)(D) keeps that
        # child out of the federal amount only.
        p = parameters(period).gov.states.me.tax.income.credits.eitc
        match_rate = where(
            has_eitc_qualifying_child(tax_unit, period),
            p.rate.with_qualifying_child,
            p.rate.no_qualifying_child,
        )
        return federal_eitc * match_rate
