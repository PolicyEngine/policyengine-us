from policyengine_us.model_api import *


class ok_count_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Count of Oklahoma exemptions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2021/511-Pkt-2021.pdf#page=9",
        # 2025 Form 511 instructions, item F (Exemptions).
        # PDF pages 8-9
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=8",
        # 2026 Form 511 instructions, item F (Exemptions)
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=8",
        # 68 O.S. 2358(E)(1)(a), as set out in SB 1452 (Laws 2024, c. 166).
        "https://www.oklegislature.gov/cf_pdf/2023-24%20ENR/SB/SB1452%20ENR.PDF#page=19",
        "https://www.law.cornell.edu/uscode/text/26/151#d_2",
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
        "https://www.law.cornell.edu/uscode/text/26/151#b",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ok.tax.income.exemptions
        # special exemption AGI eligibility (excluding Roth conversion income included in federal AGI per Form 511 instructions)
        person = tax_unit.members
        is_not_dependent = ~person("is_tax_unit_dependent", period)
        roth_conversions = tax_unit.sum(
            person("taxable_roth_conversions", period) * is_not_dependent
        )
        fagi = tax_unit("adjusted_gross_income", period) - roth_conversions
        filing_status = tax_unit("filing_status", period)
        agi_eligible = fagi <= p.special_agi_limit[filing_status]
        # Regular exemptions: 68 O.S. 2358(E)(1)(a) allows $1,000 "in lieu of
        # the personal exemptions allowed by the Internal Revenue Code", and
        # IRC 151(d)(2) sets the exemption amount to zero for an individual
        # whom another taxpayer can claim. Form 511 item F applies that rule:
        # "You may claim an exemption for yourself if you cannot be claimed as
        # a dependent on another person's return", and the same for a joint
        # spouse. The special (65 or older) and blind exemptions are separate
        # boxes with no such bar, as in 2358(E)(1)(b) and (c).
        # Each filer's own regular exemption follows that filer's own flag.
        claimable = person("claimable_as_dependent_on_another_return", period)
        head_claimable = tax_unit.any(person("is_tax_unit_head", period) & claimable)
        spouse_claimable = tax_unit.any(
            person("is_tax_unit_spouse", period) & claimable
        )
        head_regular = where(head_claimable, 0, 1)
        spouse_regular = where(spouse_claimable, 0, 1)
        # head exemptions
        age_eligible = tax_unit("age_head", period) >= p.special_age_minimum
        head_exemptions = (
            head_regular
            + where(tax_unit("blind_head", period), 1, 0)
            + where(agi_eligible & age_eligible, 1, 0)
        )
        # spouse exemptions
        age_eligible = tax_unit("age_spouse", period) >= p.special_age_minimum
        joint_spouse_exemptions = (
            spouse_regular
            + where(tax_unit("blind_spouse", period), 1, 0)
            + where(agi_eligible & age_eligible, 1, 0)
        )
        # IRC 151(b) allows an exemption for the spouse on a return that is
        # not joint when the spouse has no gross income and is not the
        # dependent of another taxpayer; 2358(E)(1)(a) replaces it with the
        # $1,000 exemption. Form 511 item F allows it on a married filing
        # separate or head of household return. The spouse is outside this
        # tax unit, so an input carries the facts.
        statuses = filing_status.possible_values
        separate_or_head_of_household = (filing_status == statuses.SEPARATE) | (
            filing_status == statuses.HEAD_OF_HOUSEHOLD
        )
        separate_return_spouse_exemption = separate_or_head_of_household & tax_unit(
            "separate_filer_spouse_exemption_eligible", period
        )
        spouse_exemptions = where(
            filing_status == statuses.JOINT,
            joint_spouse_exemptions,
            where(separate_return_spouse_exemption, 1, 0),
        )
        # dependent exemptions: each "dependent, as defined in IRC Sec. 152"
        # (item F), and a return on which the filer (or, if joint, either
        # spouse) can be claimed as a dependent has none (IRC 152(b)(1)).
        # Publication 501 excepts a return whose would-be claimant files only
        # for a refund.
        dependents = tax_unit("tax_unit_dependents", period)
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        # total number of exemptions
        return (
            head_exemptions
            + spouse_exemptions
            + where(filer_is_dependent, 0, dependents)
        )
