from policyengine_us.model_api import *


class refundable_ctc(Variable):
    value_type = float
    entity = TaxUnit
    label = "refundable CTC"
    unit = USD
    documentation = "The portion of the Child Tax Credit that is refundable."
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/24#d",
        # No refundable CTC for filers electing a section 911 exclusion.
        "https://www.law.cornell.edu/uscode/text/26/24#d_3",
        # 2021 section 24(h)(4), (i)(1)(B) and (i)(4)(C)-(D), PDF pages 57-58.
        "https://www.govinfo.gov/content/pkg/USCODE-2021-title26/pdf/USCODE-2021-title26-subtitleA.pdf#page=57",
        "https://www.irs.gov/pub/irs-prior/f1040s8--2021.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i1040s8--2021.pdf#page=4",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=91",
    )

    def formula(tax_unit, period, parameters):
        ctc = parameters(period).gov.irs.credits.ctc

        maximum_amount = tax_unit("ctc_refundable_maximum", period)

        total_ctc = tax_unit("ctc", period)

        if ctc.refundable.fully_refundable:
            # Schedule 8812 lines 12 and 14a-14b: refund only the child
            # credit after both the first ARPA reduction and ordinary
            # phaseout. Section 24(i)(1)(B) excludes the section 24(h)(4)
            # credit for other dependents from refundability.
            reduction = tax_unit("ctc_arpa_phase_out", period) + tax_unit(
                "ctc_phase_out", period
            )
            reduced_max_amount = max_(0, maximum_amount - reduction)
            return min_(reduced_max_amount, total_ctc)

        # Section 24(h)(5) excludes the credit for other dependents when
        # calculating unused credit for tax years beginning after 2024.
        other_dependent_credit = tax_unit.sum(
            tax_unit.members("ctc_adult_individual_maximum", period)
        )
        credit_for_refund = where(
            ctc.refundable.exclude_other_dependents_from_unused_credit,
            max_(0, total_ctc - other_dependent_credit),
            total_ctc,
        )
        maximum_refundable_ctc = min_(maximum_amount, credit_for_refund)

        phase_in = tax_unit("ctc_phase_in", period)
        limiting_tax = tax_unit("ctc_limiting_tax_liability", period)
        ctc_capped_by_tax = min_(credit_for_refund, limiting_tax)
        ctc_capped_by_increased_tax = min_(credit_for_refund, limiting_tax + phase_in)
        amount_ctc_would_increase = ctc_capped_by_increased_tax - ctc_capped_by_tax
        refundable_amount = min_(maximum_refundable_ctc, amount_ctc_would_increase)
        # Section 24(d)(3): the CTC is not refundable for a filer who elects to
        # exclude any amount from gross income under section 911 (Form 2555).
        barred = tax_unit("refundable_ctc_barred_by_section_911_exclusion", period)
        return where(barred, 0, refundable_amount)
