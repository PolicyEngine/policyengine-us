from policyengine_us.model_api import *


class ok_federal_eitc(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Federal earned income credit for the Oklahoma EITC computation"
    reference = (
        # 68 O.S. 2357.43
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=407197",
        # 2026 Form 511-EIC, 2020 EIC table
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-EIC.pdf#page=3",
        # HB 2962, section 2: the 2020 freeze applies from 2022
        "https://www.oklegislature.gov/cf_pdf/2021-22%20ENR/hB/HB2962%20ENR.PDF#page=9",
        # 2021 Form 511 instructions, line 16
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2021/511-Pkt-2021.pdf#page=11",
    )
    unit = USD
    defined_for = "ok_federal_eitc_eligible"
    documentation = """
    Federal EITC amount computed using FROZEN 2020 parameters for Oklahoma.

    Per 68 O.S. Section 2357.43, Oklahoma calculates its state EITC based on
    the federal EITC parameters that were in effect for tax year 2020. This
    variable computes what the federal EITC would be using those frozen
    parameters, from tax year 2022 (HB 2962, section 2). For 2020 they are
    that year's own federal rules. For 2021 and for years before 2020 the
    variable is the credit allowed on the federal return.

    This is the base amount that Oklahoma then multiplies by 5% to get the
    state credit (see ok_eitc variable).

    The formula follows the standard EITC structure:
    1. Phase-in: Credit builds up as earnings increase (at phase_in_rate)
    2. Plateau: Credit stays at maximum for a range of incomes
    3. Phase-out: Credit reduces as income exceeds phase_out_start

    Credit = min(phased_in_amount, maximum - reduction)

    Where:
    - phased_in_amount = earnings * phase_in_rate (capped at maximum)
    - reduction = phase_out_rate * (income - phase_out_start) if income > start

    2020 Federal EITC Parameters (frozen for Oklahoma):
    Children | Maximum  | Phase-in Rate | Phase-out Rate | Phase-out Start
    ---------|----------|---------------|----------------|----------------
    0        | $538     | 7.65%         | 7.65%          | $8,790
    1        | $3,584   | 34.00%        | 15.98%         | $19,330
    2        | $5,920   | 40.00%        | 21.06%         | $19,330
    3+       | $6,660   | 45.00%        | 21.06%         | $19,330
    """

    def formula(tax_unit, period, parameters):
        p_ok = parameters(period).gov.states.ok.tax.income.credits.earned_income
        # HB 2962 freezes the federal requirements at 2020 law from 2022.
        # Before that, the credit is 5% of "the earned income credit allowed
        # on your federal return" (2021 Form 511 instructions, line 16).
        # For 2021, section 9626 of the American Rescue Plan Act let a filer
        # use 2019 earned income when it was higher. The model has no input
        # for income two years back and the federal eitc variable leaves that
        # election out, so the 2021 credit here does too.
        if not p_ok.uses_2020_federal_law:
            return tax_unit("eitc", period)
        takes_up_eitc = tax_unit("takes_up_eitc", period)
        # Get maximum credit (using frozen 2020 parameters)
        maximum = tax_unit("ok_federal_eitc_maximum", period)
        # Get phased-in amount based on earnings
        phased_in = tax_unit("ok_federal_eitc_phased_in", period)
        # Get reduction based on income above phase-out threshold
        reduction = tax_unit("ok_federal_eitc_reduction", period)
        # Credit is limited by both phase-in and phase-out
        limitation = max_(0, maximum - reduction)
        current_year_credit = min_(phased_in, limitation)
        # Pub. L. 116-260, div. EE, sec. 211(a), one of the 2020 requirements
        # 68 O.S. 2357.43 adopts: when earned income is less than the
        # preceding year's, the filer may elect to compute the credit with the
        # preceding year's earned income. Form 511-EIC lines 15-20 carry the
        # 2025 and 2026 columns for this.
        # Sec. 211(b)(1) measures both years' earned income under IRC
        # 32(c)(2), so the comparison uses this year's EITC earned income and
        # the prior year's on the same basis.
        earnings = tax_unit("ok_federal_eitc_earned_income", period)
        prior_earnings = tax_unit("ok_federal_eitc_prior_year_earned_income", period)
        prior_year_credit = tax_unit(
            "ok_federal_eitc_with_prior_year_earned_income", period
        )
        may_elect = prior_earnings > earnings
        credit = where(
            may_elect,
            max_(current_year_credit, prior_year_credit),
            current_year_credit,
        )
        return credit * takes_up_eitc
