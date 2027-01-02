from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_earned_income import (
    earned_income_before_medicaid_waiver_exclusion,
)


class pr_refundable_ctc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Puerto Rico refundable Child Tax Credit"
    documentation = (
        "Positive Puerto Rico income identifies the exempt amount under section "
        "933. Otherwise, assume local wages for the payroll alternative because "
        "the model taxes all wages federally when the source is omitted. "
        "Entered taxable earnings that cover all pay mean there are no local wages."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapA-partIV-subpartA-sec24.htm",
        "https://www.irs.gov/pub/irs-prior/f1040s8--2024.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f1040ss--2024.pdf#page=2",
        "https://uscode.house.gov/us/usc/t26/s933/",
        "https://www.irs.gov/pub/irs-pdf/f1040s8.pdf",
        "https://www.law.cornell.edu/uscode/text/26/24#h_4_A",
        "https://www.law.cornell.edu/uscode/text/26/24#k_2_B_ii",
        "https://www.law.cornell.edu/uscode/text/26/24#d_3",
    )

    # This provision is part of the federal CTC legal code
    # will will merge the logic with the federal CTC once the puerto income tax structure is completed
    def formula(tax_unit, period, parameters):
        ctc = tax_unit("ctc", period)
        refundable = tax_unit("refundable_ctc", period)
        # Section 24(i)(1) excludes other dependents and switches off (d).
        if parameters(period).gov.irs.credits.ctc.refundable.fully_refundable:
            return min_(refundable, ctc)

        # Schedule 8812 line 24 needs only the EITC here. As in
        # ctc_social_security_tax, the cap on employee Social Security tax
        # already excludes excess withholding (Schedule 3, line 11) from line 23.
        eitc = tax_unit("eitc", period)

        # line 25
        reduced_ss_tax = max_(
            0,
            tax_unit("pr_refundable_ctc_social_security_tax", period) - eitc,
        )

        p = parameters(period).gov.territories.pr.tax.income.credits.refundable_ctc
        eligible = tax_unit("ctc_qualifying_children", period) >= p.min_children
        # Schedule 8812 lines 16b and 17 exclude the other dependent credit.
        maximum = tax_unit("ctc_refundable_maximum", period)
        # Line 16a subtracts credit used against federal tax. Without a source
        # entry the model taxes even section 933 wages, so follow Form 1040-SS
        # Part II, which has no federal tax offset, for those tax units.
        taxed = tax_unit("puerto_rico_income", period) > 0
        if has_input_for_period(tax_unit.simulation, "actc_earned_income", period):
            # An entered line 18a that covers all pay leaves none exempt. Filers
            # may round it to whole dollars. Work out the pay here, because
            # eitc_earned_income is zero beside another family that enters it.
            line_18a = tax_unit("actc_earned_income", period)
            pay = earned_income_before_medicaid_waiver_exclusion(tax_unit, period)
            pay = pay - tax_unit_non_dep_sum(
                "actc_excluded_medicaid_waiver_payments", tax_unit, period
            )
            # IRS wages, and with them excluded waiver pay, are zero too for
            # people who left them blank beside an entry. Count their own pay.
            person = tax_unit.members
            wages = person("employment_income", period)
            wages = wages - person("pre_tax_contributions", period)
            waiver = person("qualified_medicaid_waiver_payments", period) * ~person(
                "elects_medicaid_waiver_payments_in_actc_earned_income", period
            )
            blank = person("irs_employment_income", period) == 0
            pay = pay + tax_unit.sum(
                max_(0, wages - waiver) * blank * on_federal_return(person, period)
            )
            taxed = taxed | ((line_18a > 0) & (line_18a >= np.floor(pay)))
        unused = max_(0, ctc - tax_unit("ctc_limiting_tax_liability", period))
        limit = where(taxed, min_(maximum, unused), maximum)
        payroll = where(eligible, min_(reduced_ss_tax, limit), 0)

        # Lines 26 and 27
        credit = min_(max_(refundable, payroll), ctc)
        # Section 24(k)(2)(B)(ii) drops only the three-children condition for
        # residents of Puerto Rico. Section 24(d)(3) still denies the
        # refundable credit to a filer electing a section 911 exclusion.
        barred = tax_unit("refundable_ctc_barred_by_section_911_exclusion", period)
        return where(barred, 0, credit)
