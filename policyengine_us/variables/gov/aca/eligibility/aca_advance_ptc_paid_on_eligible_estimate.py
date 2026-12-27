from policyengine_us.model_api import *


class aca_advance_ptc_paid_on_eligible_estimate(Variable):
    value_type = bool
    entity = Person
    label = (
        "ACA advance premium tax credit paid for this person's coverage on an "
        "Exchange estimate of at least 100% FPL"
    )
    documentation = (
        "Whether advance premium tax credit payments were authorized and paid "
        "for this person's Marketplace coverage for one or more months of the "
        "year, on an Exchange estimate at enrollment that the tax unit's "
        "household income would be at least 100% of the poverty line for the "
        "year (and not more than 400% outside 2021 to 2025, when 26 U.S.C. "
        "36B(c)(1)(E) removed the 400% ceiling) (26 CFR 1.36B-2(b)(6)(i)(B) "
        "and (C)). Set it for each person whose coverage got advance "
        "payments. Below the poverty line, a tax unit in which anyone has it "
        "is an applicable taxpayer (26 CFR 1.36B-2(b)(6)). At any household "
        "income, it also carries the Exchange's finding at enrollment that "
        "this person is not eligible for Medicaid, CHIP or a Basic Health "
        "Program: an Exchange authorizes advance payments only after finding "
        "an applicant not eligible for other minimum essential coverage "
        "(45 CFR 155.305(f)(1)(ii)(B)), and 26 CFR 1.36B-2(c)(2)(v) treats "
        "'an individual' the Exchange found not eligible as not eligible for "
        "the coverage period (gov.aca.exchange_determination_coverage). The "
        "finding is each person's own. An Exchange authorizes advance "
        "payments when 'one or more applicants' in the family qualify (45 CFR "
        "155.305(f)(1)(ii)), so a family member it found eligible for "
        "Medicaid or CHIP, and whose coverage got no advance payments, stays "
        "barred: in the 2025 Form 8962 instructions' example, Tom and Nicole "
        "get no credit for their children's coverage after the Marketplace "
        "found the children eligible for CHIP. Medicaid, CHIP and Basic "
        "Health Program enrollment (medicaid_enrolled, chip_enrolled and "
        "basic_health_program_enrolled) are false for a person with this "
        "input, who is enrolled in the Marketplace plan instead. The model is "
        "annual, so the finding holds for the whole year. From 2017, the "
        "exceptions for taxpayers who give an Exchange incorrect information "
        "with intentional or reckless disregard for the facts (26 CFR "
        "1.36B-2(b)(6)(ii), the last three sentences of 1.36B-2(c)(2)(v), and "
        "1.36B-2(e)(2)) are applied by leaving this false. The model sets the "
        "cost-sharing reduction category from actual household income, not "
        "the Exchange's estimate (45 CFR 155.305(g) uses expected income), "
        "because it has no input for the estimate."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(b)(6)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(2)(v)",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(f)(1)(ii)",
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=6",
    )
