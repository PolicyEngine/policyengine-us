from policyengine_us.model_api import *


class nm_premium_assistance_fpl_ratio(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico Premium Assistance income as a share of the poverty line"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.NM
    reference = (
        # 8.401.2.7(G) and 8.401.2.8(D)(1)(a) NMAC.
        "https://prod-rf-lambda.rtssaas.com/PublicFiles/d89c47bd0d70402dba89b03a22bda6d1/45b8668e-460f-45cd-804f-92ee3d442343/8.401.2.html",
        # PY2026 and PY2027 MAP manuals, premium assistance formulas.
        "https://api.realfile.rtsclients.com/PublicFiles/6c91aefc960e463485b3474662fd7fd2/15a6c1dd-e12b-4ffb-95af-bb54262218f3/FINAL-PY26%20%20MAP%20Policy%20and%20Procedures%20Manual.pdf#page=5",
        "https://api.realfile.rtsclients.com/PublicFiles/6c91aefc960e463485b3474662fd7fd2/b61d3073-c0e6-4426-bb40-4cfef26fdca4/FINAL%202027%20MAP%20Policy%20and%20Procedures%20Manual.pdf#page=5",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-B/part-155/subpart-D/section-155.300#p-155.300(a)",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-B/part-155/subpart-D/section-155.305#p-155.305(f)",
    )
    documentation = (
        "Household income as an exact share of the federal poverty line, the "
        "one New Mexico ratio the premium assistance income limits read: ACA "
        "MAGI, with negative income counted as zero, over aca_fpg. Unlike "
        "aca_magi_fraction it is not truncated to whole percentage points. "
        "8.401.2.7(G) NMAC defines the poverty line for the Exchange coverage "
        "year. 8.401.2.8(D)(1)(a) NMAC and the PY2026 and PY2027 MAP manuals "
        "use household income under 45 CFR 155.305(f). The model uses the ACA "
        "tax family and the most recent guideline published by the first day "
        "of open enrollment under 45 CFR 155.300(a). A nonpositive guideline "
        "gives an infinite ratio. The quotient is taken in float64 and stored in "
        "float32; for the 100%, 200% and 400% limits, which are powers of two, "
        "that rounding cannot move a ratio of the stored income and guideline "
        "onto or across a limit."
    )

    def formula(tax_unit, period, parameters):
        magi = max_(tax_unit("aca_magi", period), 0).astype(np.float64)
        guideline = tax_unit("aca_fpg", period)
        has_guideline = guideline > 0
        ratio = magi / where(has_guideline, guideline, 1)
        return where(has_guideline, ratio, np.inf)
