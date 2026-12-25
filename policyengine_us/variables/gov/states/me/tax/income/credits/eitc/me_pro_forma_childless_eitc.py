from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import eitc_section_911_eligible


class me_pro_forma_childless_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maine pro forma federal EITC for the childless age expansion"
    unit = USD
    documentation = (
        "Federal earned income credit recomputed for the 18-24 childless "
        "cohort Maine restores under 36 M.R.S. § 5219-S(5)-(6), ignoring the "
        "federal minimum-age floor. The other federal § 32 requirements "
        "(marital status, earnings, phase-out, investment income, the bar on section 911 "
        "claimants) still apply. Section 5219-S(7) also accepts an ITIN in "
        "place of an SSN from 2021, which this variable does not yet model: "
        "it still requires an SSN."
    )
    definition_period = YEAR
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5219-S.html",
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=6",
        # Maine Revenue Services, Worksheet for Earned Income Tax Credit (2024,
        # revised December 2024): complete Steps 1 through 6 of the federal
        # Form 1040 line 27 instructions, changing only the TIN and age answers.
        "https://www.maine.gov/revenue/sites/maine.gov.revenue/files/inline-files/24_earned_income_cred_ff_0.pdf",
        # 2024 Form 1040 instructions, EIC Step 1, question 3: "Are you filing
        # Form 2555 ...? Yes. STOP You can't take the credit."
        "https://www.irs.gov/pub/irs-prior/i1040gi--2024.pdf#page=38",
    )
    defined_for = "me_childless_eitc_age_eligible"

    def formula(tax_unit, period, parameters):
        # § 5219-S(5): the credit "must be calculated in the same manner as it
        # would be calculated if that individual were eligible for a federal
        # earned income credit." The federal phase-in and reduction amounts are
        # age-independent, so the pro forma equals the ordinary federal EITC
        # computation with the demographic (age) gate dropped, retaining the
        # investment-income and identification (SSN) requirements of § 32.
        # Section 5219-S(7) accepts an ITIN from 2021; the SSN test below
        # does not yet reflect that.
        phased_in = tax_unit("eitc_phased_in", period)
        maximum = tax_unit("eitc_maximum", period)
        reduction = tax_unit("eitc_reduction", period)
        investment_eligible = tax_unit("eitc_investment_income_eligible", period)
        filer_has_ssn = tax_unit("filer_meets_eitc_identification_requirements", period)
        # § 5219-S(6) also requires the qualifications of IRC
        # 32(c)(1)(A)(ii)(III): the filer may not be a dependent of another
        # taxpayer, and on a joint return neither spouse may be (Publication
        # 596, Rule 12).
        dependent_filer = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        # § 5219-S(6) gives "eligible individual" "the same meaning as under
        # Section 32(c)(1) of the Code", and § 32(c)(1)(C) excludes an
        # individual who claims the benefits of section 911. The Maine
        # worksheet keeps the federal Form 2555 stop.
        section_911_eligible = eitc_section_911_eligible(tax_unit, period)
        # IRC 32(d)(2)(B) requires a qualifying child for the separated
        # spouse exception, which a childless filer cannot satisfy.
        marital_eligible = tax_unit("eitc_marital_eligible", period)
        return (
            min_(phased_in, max_(0, maximum - reduction))
            * investment_eligible
            * filer_has_ssn
            * ~dependent_filer
            * section_911_eligible
            * marital_eligible
        )
