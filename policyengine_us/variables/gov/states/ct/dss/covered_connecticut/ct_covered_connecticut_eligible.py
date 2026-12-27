from policyengine_us.model_api import *


class ct_covered_connecticut_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Covered Connecticut Program"
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/2021/act/pa/pdf/2021PA-00002-R00SB-01202SS1-PA.pdf#page=22",
        # C.G.S. 19a-754c, 2023 revision, the text for 2023 through 2025.
        "https://www.cga.ct.gov/2023/pub/chap_368dd.htm#sec_19a-754c",
        # C.G.S. 19a-754c(b)(1)(C)(iv), the codified income limit.
        "https://www.cga.ct.gov/current/pub/chap_368dd.htm#sec_19a-754c",
        # PDF pages 706-707: Public Act 26-68, Sec. 462, re-enacting C.G.S.
        # 19a-754c(b)(1), including the 175% limit and the age 19 to 64 range.
        "https://www.cga.ct.gov/2026/ACT/PA/PDF/2026PA-00068-R00SB-00001-PA.PDF#page=706",
        "https://portal.ct.gov/dss/health-and-home-care/covered-connecticut-program",
        # Access Health CT's plan year 2026 chart sets the Covered Connecticut
        # limit at 175% of the 2025 guideline, by household size.
        "https://www.accesshealthct.com/wp-content/uploads/2026/04/FPL-OE13-Plan-Year-2026_ADA-1.pdf#page=1",
    )
    documentation = (
        "A tax unit is eligible for the Covered Connecticut Program when the "
        "program is in effect, at least one member qualifies "
        "(ct_covered_connecticut_eligible_person), and household ACA MAGI is "
        "at or below 175% "
        "of the federal poverty line for the premium tax credit tax family "
        "(aca_fpg, the prior-year guideline), measured as the exact ratio "
        "rather than the truncated aca_magi_fraction. Connecticut imposes "
        "no minimum-income "
        "floor. The member test has the federal ACA premium tax credit (which "
        "embeds on-Marketplace enrollment, the married-filing-separately "
        "exclusion, the federal required-contribution income test and the "
        "exclusion of Medicaid-eligible people), the statute's age and family "
        "groups, and its rule that income, not immigration status, keeps the "
        "member out of Medicaid. The choice of a silver plan is tested in "
        "assigned_ct_covered_connecticut."
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.covered_connecticut
        in_effect = p.in_effect
        # At least one member must qualify, the federal ACA PTC included.
        has_eligible_member = tax_unit.any(
            tax_unit.members("ct_covered_connecticut_eligible_person", period)
        )
        # C.G.S. 19a-754c(b)(1)(C)(iv) covers "household income up to one
        # hundred seventy-five per cent of the federal poverty level", which
        # DSS applies "up to an[d] including 175%". Test the exact ratio, not
        # the truncated aca_magi_fraction: truncation maps 175.00%-175.99% to
        # 1.75, which would admit incomes above 175%. The statute does not
        # define the poverty level or household size. Access Health CT's chart
        # uses the prior-year guideline and enrollees must qualify for the
        # federal credit, so this uses aca_fpg, the line that credit divides
        # by. No source says how to size a household with a claimable spouse.
        magi = max_(tax_unit("aca_magi", period), 0)
        fpg = tax_unit("aca_fpg", period)
        # Divide in float64: a float32 quotient can round a ratio just above
        # a limit down onto it.
        exact_magi_frac = magi.astype(np.float64) / fpg
        income_eligible = exact_magi_frac <= p.fpl_limit
        return in_effect & has_eligible_member & income_eligible
