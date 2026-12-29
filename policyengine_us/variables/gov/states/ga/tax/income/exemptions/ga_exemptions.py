from policyengine_us.model_api import *


class ga_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia Exemptions"
    defined_for = StateCode.GA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://apps.dor.ga.gov/FillableForms/PDFViewer/Index?form=2022GA500",
        # 2025 IT-511, Lines 7a-d: "Georgia follows the Federal rules for
        # qualified dependents."
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=16",
        # IRC 152(b)(1).
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partV-sec152.htm",
        "https://advance.lexis.com/documentpage/?pdmfid=1000516&crid=2c053fd5-32c1-4cc1-86b0-36aaade9da5b&pdistocdocslideraccess=true&config=00JAA1MDBlYzczZi1lYjFlLTQxMTgtYWE3OS02YTgyOGM2NWJlMDYKAFBvZENhdGFsb2feed0oM9qoQOMCSJFX5qkd&pddocfullpath=%2Fshared%2Fdocument%2Fstatutes-legislation%2Furn%3AcontentItem%3A6348-G0H1-DYB7-W3JT-00008-00&pdcomponentid=234187&pdtocnodeidentifier=ABWAALAADAAL&ecomp=k2vckkk&prid=4862391c-e031-443f-ad52-ae86c6bb5ce2",
        # 2026 IT-511, Lines 7a-c and 14 (PDF pages 16-17).
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=16",
        # HB 481 (2019) Section 12, amending O.C.G.A. § 48-7-26(a).
        "https://gov.georgia.gov/document/signed-legislation/hb-481pdf/download#page=9",
        "https://dor.georgia.gov/life-act-guidance",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ga.tax.income.exemptions
        # Dependent exemptions. Georgia follows the federal rules for qualified
        # dependents, so a return on which the filer (or, if joint, either
        # spouse) can be claimed as a dependent has none (IRC 152(b)(1)). The
        # 2021-2023 personal exemption has no such rule.
        dependents = tax_unit("tax_unit_dependents", period)
        if p.unborn_child.in_effect:
            # O.C.G.A. § 48-7-26(a), as amended by HB 481 (2019) Section 12:
            # an unborn child with a detectable human heartbeat is a
            # dependent. Only the filers' pregnancies count, so a dependent's
            # pregnancy adds nothing. A child born during the year counts
            # once, as a born dependent, so enter current_pregnancies only
            # for a child not yet born at the end of the year.
            unborn = tax_unit_non_dep_add(tax_unit, period, ["current_pregnancies"])
            dependents = dependents + unborn
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependent_exemptions = where(filer_is_dependent, 0, dependents) * p.dependent

        # total exemptions
        if p.personal.availability:
            filing_status = tax_unit("filing_status", period)
            personal_exemptions = p.personal.amount[filing_status]
            return personal_exemptions + dependent_exemptions
        return dependent_exemptions
