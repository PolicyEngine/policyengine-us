from policyengine_us.model_api import *


class ca_middle_class_tax_refund(Variable):
    value_type = float
    entity = TaxUnit
    label = "California Middle Class Tax Refund"
    documentation = (
        "One-time California Middle Class Tax Refund (Better for Families Tax "
        "Refund) under Welfare and Institutions Code section 8161, paid from "
        "October 2022 to January 2023 and determined from the 2020 California "
        "return. PolicyEngine attributes it to eligibility tax year 2020 through "
        "ca_refundable_credits. The amount is zero outside 2020."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=8161",
        "https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202120220AB192",
        "https://www.ftb.ca.gov/tax-pros/law/legislation/2021-2022/AB192-061322-062622.pdf#page=2",
        "https://www.ftb.ca.gov/about-ftb/newsroom/public-service-bulletins/2022/13.html",
        "https://www.ftb.ca.gov/about-ftb/newsroom/middle-class-tax-refund/middle-class-tax-refund.html",
    )
    defined_for = StateCode.CA
    # Not modeled: filing the 2020 return by October 15, 2021 (February 15,
    # 2022 for pending-ITIN filers), six or more months of 2020 residency,
    # residency on the payment date (section 8161(b)(4)(A)(i)-(iii) and (B)),
    # and the (b)(4)(C) exclusion of a single filer without a dependent who
    # died or was incarcerated before payment. All are treated as met for a
    # full-year California tax unit.

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ca.tax.income.credits.middle_class_tax_refund
        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        joint = filing_status == statuses.JOINT
        head_or_surviving_spouse = (filing_status == statuses.HEAD_OF_HOUSEHOLD) | (
            filing_status == statuses.SURVIVING_SPOUSE
        )
        # Section 8161(b)(1) bands read "$X or less" and "more than $X" of
        # 2020 California AGI, so the scales are keyed at band tops.
        agi = tax_unit("ca_agi", period)
        base_amount = select(
            [joint, head_or_surviving_spouse],
            [
                p.amount.joint.calc(agi, right=True),
                p.amount.head_of_household.calc(agi, right=True),
            ],
            default=p.amount.other.calc(agi, right=True),
        )
        dependent_supplement = select(
            [joint, head_or_surviving_spouse],
            [
                p.dependent_supplement.joint.calc(agi, right=True),
                p.dependent_supplement.head_of_household.calc(agi, right=True),
            ],
            default=p.dependent_supplement.other.calc(agi, right=True),
        )
        # One supplement if the return claimed the RTC 17054(d)(1) dependent
        # credit for one or more dependents. A return on which a filer can be
        # claimed claims no dependents (IRC 152(b)(1)) unless the claimant
        # files only for a refund, matching ca_exemptions.
        dependent_filer_return = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        claimed_dependent = (
            tax_unit("tax_unit_dependents", period) > 0
        ) & ~dependent_filer_return
        # Section 8161(b)(4)(A)(iv) and (c): a qualified recipient cannot be
        # claimed as a dependent by another taxpayer, and spouses filing
        # jointly are one qualified recipient with one payment.
        qualified = tax_unit("head_spouse_count_not_dependent_elsewhere", period) > 0
        return qualified * (base_amount + claimed_dependent * dependent_supplement)
