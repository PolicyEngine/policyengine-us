from policyengine_us.model_api import *


class pr_refundable_ctc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Puerto Rico refundable Child Tax Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapA-partIV-subpartA-sec24.htm",
        "https://www.irs.gov/pub/irs-prior/f1040s8--2024.pdf#page=2",
        "https://www.irs.gov/pub/irs-pdf/f1040s8.pdf",
        "https://www.law.cornell.edu/uscode/text/26/24#h_4_A",
        "https://www.law.cornell.edu/uscode/text/26/24#k_2_B_ii",
        "https://www.law.cornell.edu/uscode/text/26/24#d_3",
    )

    # This provision is part of the federal CTC legal code
    # will will merge the logic with the federal CTC once the puerto income tax structure is completed
    def formula(tax_unit, period, parameters):
        # Schedule 8812 line 24 needs only the EITC here. As in
        # ctc_social_security_tax, the cap on employee Social Security tax
        # already excludes excess withholding (Schedule 3, line 11) from line 23.
        eitc = tax_unit("eitc", period)

        # line 25
        reduced_ss_tax = max_(
            0,
            tax_unit("pr_refundable_ctc_social_security_tax", period) - eitc,
        )

        # line 26
        base_credit = max_(tax_unit("refundable_ctc", period), reduced_ss_tax)

        # line 27
        credit = min_(base_credit, tax_unit("ctc", period))
        # Section 24(k)(2)(B)(ii) drops only the three-children condition for
        # residents of Puerto Rico. Section 24(d)(3) still denies the
        # refundable credit to a filer electing a section 911 exclusion.
        barred = tax_unit("refundable_ctc_barred_by_section_911_exclusion", period)
        return where(barred, 0, credit)
