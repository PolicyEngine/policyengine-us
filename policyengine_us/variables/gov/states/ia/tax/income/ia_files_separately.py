from policyengine_us.model_api import *


def separate_exemption_credit(tax_unit, period, exemption):
    # Iowa Code § 422.12(2) and IA 1040 instructions (2021 and 2022,
    # page 10): neither spouse can use the other's unused credit.
    person = tax_unit.members
    adult = person("is_tax_unit_head_or_spouse", period)
    elderly = person("age", period) >= exemption.elderly_age
    additional = elderly.astype(int) + person("is_blind", period)
    credit = exemption.personal + additional * exemption.additional
    base = person("ia_base_tax_indiv", period)
    amt = person("ia_amt_indiv", period)
    tax = base + amt
    adult_tax = tax_unit.sum(adult * base) + tax_unit.sum(adult * amt)
    usable = tax_unit.sum(adult * min_(tax, credit))

    # Keep the original calculation when dependent credits have no
    # assigned column or supplied totals don't match the two adults.
    status = tax_unit("filing_status", period)
    eligible = (
        # Availability is backdated before the first documented IA 1040.
        (period.start.year >= 2021)
        & (status == status.possible_values.JOINT)
        & (tax_unit.sum(adult) == 2)
        & (tax_unit.sum(adult * credit) == tax_unit("ia_exemption_credit", period))
        & (adult_tax.astype(tax.dtype) == tax_unit("ia_income_tax_indiv", period))
    )
    return eligible, usable


class ia_files_separately(Variable):
    value_type = bool
    entity = TaxUnit
    label = "married couple files separately on Iowa tax return"
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/sites/default/files/2022-01/IA1040%2841-001%29.pdf",
        "https://revenue.iowa.gov/media/2650/download?inline",
        "https://revenue.iowa.gov/sites/default/files/2023-01/2022IA1040%2841001%29.pdf",
        "https://revenue.iowa.gov/media/2721/download?inline",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.ia.tax.income.married_filing_separately_on_same_return
        if p.availability:
            itax_indiv = tax_unit("ia_income_tax_indiv", period)
            itax_joint = tax_unit("ia_income_tax_joint", period)
            exemption = parameters(period).gov.states.ia.tax.income.credits.exemption
            eligible, usable = separate_exemption_credit(tax_unit, period, exemption)
            joint_credit = tax_unit("ia_exemption_credit", period)
            return where(
                eligible,
                max_(0, itax_indiv - usable) < max_(0, itax_joint - joint_credit),
                itax_indiv < itax_joint,
            )
        return False
