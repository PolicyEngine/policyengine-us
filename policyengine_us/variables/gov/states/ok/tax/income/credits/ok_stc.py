from policyengine_us.model_api import *


class ok_stc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma sales tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # 2025 Form 538-S (Sales Tax Relief Credit form)
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/538-S-2025.pdf",
        # 2026 Form 538-S
        # PDF pages 1-3
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/538-S.pdf#page=1",
        # 68 O.S. 5011, as codified: (C) who may claim, (D) the amount.
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93282",
        # OAC 710:50-15-96
        # PDF pages 81-83
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/resources/rules-and-policies/agency-rules/2026/Chapter50-Income-2026.pdf#page=81",
    )
    defined_for = StateCode.OK
    documentation = """
    Oklahoma Sales Tax Relief Credit.

    This refundable credit provides $40 per allowable exemption to help offset
    sales taxes paid by low-income Oklahoma residents.

    Eligibility has TWO alternative pathways:

    Pathway 1 - Low income (no other requirements):
    - Gross household income <= $20,000
    - Not receiving TANF benefits

    Pathway 2 - Moderate income with qualifying circumstances:
    - Gross household income <= $50,000
    - AND at least one of:
      * Has dependents, OR
      * Head or spouse is age 65+, OR
      * Head or spouse is disabled
    - Not receiving TANF benefits

    Credit calculation:
    - $40 per allowable personal exemption (head, spouse, and dependents),
      not counting the 65-or-older and blind exemptions. A filer who can be
      claimed as a dependent on another return has no exemption, and a
      return on which the filer (or, if joint, either spouse) can be claimed
      has no dependents.

    Example 1 - Pathway 1 (low income):
    - Gross income: $18,000 (eligible under $20,000 limit)
    - Household size: 3 (head + spouse + 1 child)
    - Credit: 3 * $40 = $120

    Example 2 - Pathway 2 (moderate income, elderly):
    - Gross income: $35,000 (over $20,000 but under $50,000)
    - Head age: 67 (qualifies as elderly)
    - Household size: 2
    - Credit: 2 * $40 = $80

    Example 3 - Pathway 2 (moderate income, has dependents):
    - Gross income: $45,000 (over $20,000 but under $50,000)
    - Has 2 dependent children (qualifies)
    - Household size: 4
    - Credit: 4 * $40 = $160

    Example 4 - Not eligible:
    - Gross income: $25,000 (over $20,000, so Pathway 1 fails)
    - No dependents, not elderly, not disabled (Pathway 2 fails)
    - Credit: $0

    Note: TANF recipients are NOT eligible for this credit, and neither is
    a return whose filers all died during the year: 68 O.S. 5011(C) lets
    only a full-year resident claim. Gross household income for this credit
    leaves out 401(k) and 403(b) deferrals and deductible traditional IRA
    contributions (ok_stc_gross_income).
    """

    def formula(tax_unit, period, parameters):
        # For details, see Form 538-S in the 511 packets referenced above
        p = parameters(period).gov.states.ok.tax.income.credits.sales_tax
        # Exclusion: TANF recipients are not eligible. Use actual enrollment
        # (is_tanf_enrolled) rather than the modeled ok_tanf benefit, so that
        # tax filers who are not receiving TANF still qualify even when the
        # model would impute TANF eligibility for them.
        # Form 538-S (page 3) and OAC 710:50-15-96(g)(1) bar "persons who have
        # received" TANF for any month, and 68 O.S. 5013(B) pays the relief
        # of TANF recipients in their monthly benefit. Bar only a tax unit
        # with a member in the TANF assistance unit of an enrolled family in
        # some month, so a co-resident outside the assistance unit keeps the
        # credit.
        person = tax_unit.members
        received_tanf = False
        for month in period.get_subperiods(MONTH):
            received_tanf = received_tanf | (
                person.spm_unit("is_tanf_enrolled", month)
                & person("ok_tanf_is_assistance_unit_member", month)
            )
        tanf_ineligible = tax_unit.any(received_tanf)
        # 68 O.S. 5011(C): only "an individual who is a resident of and is
        # domiciled in this state during the entire calendar year" may
        # claim, so a return whose filers all died during the year has no
        # claimant. A surviving spouse claims on the joint return.
        filer = person("is_tax_unit_head_or_spouse", period)
        has_claimant = tax_unit.any(filer & ~person("is_deceased", period))
        # Gross household income for the sales tax credit, which leaves out
        # deferred income until it is distributed.
        income = tax_unit("ok_stc_gross_income", period)
        # Pathway 1: Low income (gross income <= $20,000)
        income_eligible1 = income <= p.income_limit1
        # Pathway 2: Moderate income with qualifying circumstances
        # Must have dependents, or be elderly (65+), or be disabled. The
        # dependent must "qualify and be claimed as a dependent for federal
        # income tax purposes" (Form 538-S instructions), and a return on
        # which the filer (or, if joint, either spouse) can be claimed as a
        # dependent has none (IRC 152(b)(1)).
        # Publication 501 excepts a return whose would-be claimant files only
        # for a refund.
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        has_dependents = (tax_unit("tax_unit_dependents", period) > 0) & ~(
            filer_is_dependent
        )
        elderly_head_or_spouse = (
            tax_unit("greater_age_head_spouse", period) >= p.age_minimum
        )
        disabled_head_or_spouse = tax_unit("disabled_tax_unit_head_or_spouse", period)
        unit_eligible = (
            has_dependents | elderly_head_or_spouse | disabled_head_or_spouse
        )
        # Pathway 2 requires qualifying circumstance AND income <= $50,000
        income_eligible2 = unit_eligible & (income <= p.income_limit2)
        # Overall eligibility: a claimant, not on TANF, and Pathway 1 or 2
        eligible = (
            has_claimant & ~tanf_ineligible & (income_eligible1 | income_eligible2)
        )
        # 68 O.S. 5011(D): $40 times "the number of allowable personal
        # exemptions", those the Oklahoma Income Tax Act allows other than the
        # 65-or-older and blind exemptions. Those are the federal personal
        # exemptions (68 O.S. 2358(E)(1)(a) and IRC 151(d)(2)): one per filer
        # who cannot be claimed as a dependent, plus the dependents when no
        # filer can be claimed.
        # 68 O.S. 5011(D)(2) also leaves out an inmate's exemption. A spouse
        # who died during the year keeps the exemption on the survivor's
        # joint return (ok_stc_exemptions).
        qualified_exemptions = tax_unit("ok_stc_exemptions", period)
        return eligible * qualified_exemptions * p.amount
