from policyengine_us.model_api import *


class co_premium_assistance_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for Colorado Premium Assistance"
    definition_period = YEAR
    defined_for = StateCode.CO
    # A tax unit is eligible for Colorado Premium Assistance when the program is
    # in effect, at least one member is eligible for the federal ACA premium tax
    # credit, the household receives that credit, and household income is at or
    # below the 400% federal poverty line ceiling, on the exact ratio of ACA
    # MAGI to aca_fpg (the prior-year guideline for the section 36B tax
    # family). A household receives the credit if the year's credit is positive
    # or if advance payments of it are reported for a member who is eligible.
    # Regulation 4-2-78 Section 4.C sets a 400%-inclusive ceiling with no
    # explicit lower bound.
    reference = (
        # Amended Regulation 4-2-78 (3 CCR 702-4), Section 5.B and the 400%-
        # inclusive income ceiling in Section 4.C. Adopted via the DOI notice
        # below (which returns HTTP 403 to non-browser user agents).
        "https://drive.google.com/file/d/1GkpvQTauvS4hr97_CSfkSEQCnoYjqrJI/view",
        "https://doi.colorado.gov/announcements/notice-of-adoption-amended-regulation-4-2-78-concerning-health-insurance",
        # Amended Regulation 4-2-78 (3 CCR 702-4, effective 2026-09-30),
        # Section 2 (carrier payments pursuant to C.R.S. 10-16-1205(1)(b)(II),
        # which covers Coloradans who receive the premium tax credit, as does
        # Section 6.A), Section 3 (2027 benefit year and annually thereafter)
        # and the 400%-inclusive income ceiling in Section 4.C.
        "https://doi.colorado.gov/sites/doi/files/documents/Amended%204-2-78%20Concerning%20HIAE%20On-Exchange%20Subsidies_0.pdf#page=1",
        # SB20-215, C.R.S. 10-16-1205(1)(b)(II) (payment authority).
        "https://content.leg.colorado.gov/sites/default/files/2020a_215_signed.pdf#page=8",
        # HB25B-1006, C.R.S. 10-16-1205(2)(e)(I)(B) (2026 funding).
        "https://content.leg.colorado.gov/sites/default/files/documents/2025B/bills/2025b_1006_enr.pdf#page=2",
        "https://connectforhealthco.com/new-customers/tips-for-choosing-a-plan/colorado-premium-assistance/",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.doi.premium_assistance
        if not p.in_effect:
            return False
        # At least one member must be eligible for the federal ACA PTC. This
        # gate embeds on-Marketplace enrollment (pays_aca_premium), the MFS
        # exclusion, immigration/TIN status, and the required-contribution
        # income test.
        person = tax_unit.members
        ptc_eligible = person("is_aca_ptc_eligible", period)
        aptc_eligible = tax_unit.any(ptc_eligible)
        # Regulation 4-2-78 Section 4.C defines an eligible enrollee by
        # household income "no greater than 400% of the Federal Poverty Level"
        # and states no lower bound. Test the exact ratio, not the truncated
        # aca_magi_fraction: truncation maps 400.00%-400.99% to 4.00, which
        # would admit incomes above 400%. The regulation doesn't define the
        # guideline year or household size for the poverty line, so this uses
        # aca_fpg, the line the federal credit required above divides by.
        magi = max_(tax_unit("aca_magi", period), 0)
        fpg = tax_unit("aca_fpg", period)
        # Divide in float64: a float32 quotient can round a ratio just above
        # a limit down onto it.
        exact_magi_frac = magi.astype(np.float64) / fpg
        income_eligible = exact_magi_frac <= p.fpl_limit.upper
        # C.R.S. 10-16-1205(1)(b)(II) requires PTC receipt, not just
        # eligibility. A positive annual credit stands for receipt. So do
        # advance payments reported for an eligible member, even if the
        # household's actual income leaves no credit for the year: Colorado
        # pays its assistance upfront, and co_premium_assistance models no
        # reconciliation. The input is true for payments in one or more months
        # of the year, and the assistance then covers the whole year, as
        # co_premium_assistance assumes for everyone.
        has_annual_credit = tax_unit("aca_ptc", period) > 0
        paid_in_advance = person("aca_advance_ptc_paid_on_eligible_estimate", period)
        receives_ptc = has_annual_credit | tax_unit.any(ptc_eligible & paid_in_advance)
        return aptc_eligible & income_eligible & receives_ptc
