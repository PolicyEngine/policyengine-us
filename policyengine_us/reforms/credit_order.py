from policyengine_core.periods import instant


def set_personal_credit_order(
    credits, preceding, *, start, stop=None, include_ctc=True
):
    """Set the reform credit lists within its effective dates."""
    scholarship_start = instant("2027-01-01")
    scholarship_credit = ["federal_scholarship_tax_credit"]
    after_ctc = preceding + (["non_refundable_ctc"] if include_ctc else [])
    for parameter, prefix, suffix in (
        (credits.non_refundable, after_ctc, ["residential_clean_energy_credit"]),
        (credits.residential_clean_energy.preceding_credits, preceding, []),
    ):
        parameter.update(
            start=start, stop=scholarship_start.offset(-1, "day"), value=prefix + suffix
        )
        parameter.update(
            start=scholarship_start,
            stop=stop,
            value=prefix + scholarship_credit + suffix,
        )

    credits.ctc_tax_liability_limit.preceding_credits.update(
        start=start, stop=stop, value=preceding
    )
    credits.federal_scholarship.preceding_credits.update(
        start=scholarship_start, stop=stop, value=preceding
    )
