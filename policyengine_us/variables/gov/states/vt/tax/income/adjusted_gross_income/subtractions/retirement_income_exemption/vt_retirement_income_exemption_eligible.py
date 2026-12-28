from policyengine_us.model_api import *


class vt_retirement_income_exemption_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Vermont retirement income exemption eligibility status"
    reference = (
        "https://legislature.vermont.gov/statutes/section/32/151/05811",  # Titl. 32 V.S.A. § 5811(21)(B)(iv)
        "https://legislature.vermont.gov/statutes/section/32/151/05830e",  # Titl. 32 V.S.A. § 5830e
        "https://tax.vermont.gov/sites/tax/files/documents/IN-112%20Instr-2022.pdf#page=3",  # Instruction for 2022 SCHEDULE IN-112 - RETIREMENT INCOME EXEMPTION WORKSHEET
        "https://tax.vermont.gov/individuals/seniors-and-retirees",  # Instruction for exemption from different retirement system
    )
    defined_for = StateCode.VT
    documentation = "Vermont filers use below criteria to check whether the tax unit is eligible for vermont retirement income exemption."

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        agi = tax_unit("adjusted_gross_income", period)
        p = parameters(period).gov.states.vt.tax.income.agi.retirement_income_exemption
        tax_unit_taxable_social_security = tax_unit(
            "tax_unit_taxable_social_security", period
        )
        vt_military_retirement_pay_exclusion = tax_unit(
            "vt_military_retirement_pay_exclusion", period
        )
        vt_csrs_retirement_pay_exclusion = tax_unit(
            "vt_csrs_retirement_pay_exclusion", period
        )

        if p.military_retirement.income_based_structure.in_effect:
            # Under 32 V.S.A. § 5830e(d) and (e)(2), the military exclusion
            # has its own AGI phaseout and may be elected independently.
            ss_eligible = (tax_unit_taxable_social_security > 0) & (
                agi < p.social_security.reduction.end[filing_status]
            )
            csrs_eligible = (vt_csrs_retirement_pay_exclusion > 0) & (
                agi < p.csrs.reduction.end[filing_status]
            )
            military_eligible = vt_military_retirement_pay_exclusion > 0
            return ss_eligible | csrs_eligible | military_eligible

        # Dependents' income is not in federal AGI; they report it on their
        # own return, so only the head's and spouse's pay counts.
        retirement_sources = [
            "tax_unit_taxable_social_security",
            "military_retirement_pay",
            "csrs_retirement_pay",
        ]
        retirement_income = tax_unit_non_dep_add(
            tax_unit,
            period,
            retirement_sources,
        )
        retirement_income_qualified = retirement_income > 0
        # Through 2024, use the phaseout threshold for the single election.
        larger_retirement_income = max_(
            tax_unit_taxable_social_security,
            vt_military_retirement_pay_exclusion,
        )
        chosen_retirement_income = max_(
            larger_retirement_income, vt_csrs_retirement_pay_exclusion
        )
        use_ss = tax_unit_taxable_social_security == chosen_retirement_income
        reduction_end = where(
            use_ss,
            p.social_security.reduction.end[filing_status],
            p.csrs.reduction.end[filing_status],
        )
        return retirement_income_qualified & (agi < reduction_end)
