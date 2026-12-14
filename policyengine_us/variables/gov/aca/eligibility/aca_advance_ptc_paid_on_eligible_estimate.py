from policyengine_us.model_api import *


class aca_advance_ptc_paid_on_eligible_estimate(Variable):
    value_type = bool
    entity = TaxUnit
    label = (
        "ACA advance premium tax credit paid on an Exchange estimate of at least "
        "100% FPL"
    )
    documentation = (
        "Whether an Exchange estimated at enrollment that the tax unit's household "
        "income would be at least 100% of the poverty line for the year (and not "
        "more than 400% outside 2021 to 2025, when 26 U.S.C. 36B(c)(1)(E) removed "
        "the 400% ceiling), and advance premium tax credit payments were "
        "authorized and paid for one or more months of the year (26 CFR "
        "1.36B-2(b)(6)(i)(B) and (C)). Below the poverty line, this makes the "
        "tax unit an applicable taxpayer (26 CFR 1.36B-2(b)(6)). At any "
        "household income, it also carries the Exchange's finding at enrollment "
        "that the tax-family members are not eligible for Medicaid, CHIP or a "
        "Basic Health Program: an Exchange authorizes advance payments only "
        "after finding an applicant not eligible for other minimum essential "
        "coverage (45 CFR 155.305(f)(1)(ii)(B)), and 26 CFR 1.36B-2(c)(2)(v) "
        "keeps that finding for the coverage period "
        "(gov.aca.exchange_determination_coverage). The input is a tax-unit "
        "flag and the model is annual, so the finding applies to every "
        "tax-family member for the whole year, including a member an Exchange "
        "found eligible for Medicaid or CHIP while others in the family received "
        "advance payments. From 2017, the exceptions for taxpayers who give an "
        "Exchange incorrect information with intentional or reckless disregard "
        "for the facts (26 CFR 1.36B-2(b)(6)(ii), the last three sentences of "
        "1.36B-2(c)(2)(v), and 1.36B-2(e)(2)) are applied by leaving this false. "
        "The model sets the cost-sharing reduction category from actual "
        "household income, not the Exchange's estimate (45 CFR 155.305(g) uses "
        "expected income), because it has no input for the estimate."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(b)(6)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(2)(v)",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(f)(1)(ii)(B)",
    )
