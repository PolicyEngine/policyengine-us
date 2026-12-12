from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


class dependent_standard_deduction(Variable):
    value_type = float
    entity = Person
    label = "Dependent's standard deduction"
    unit = USD
    documentation = (
        "The standard deduction on a tax unit dependent's own federal income "
        "tax return under IRC 63(c)(5) and (f): the basic standard deduction "
        "limited to the greater of the dependent floor or earned income plus "
        "the earned income addition (capped at the regular Single or Married "
        "Filing Separately amount), plus any additional amount for age 65+ or "
        "blindness. Zero when married filing separately and the spouse "
        "itemizes (IRC 63(c)(6)(A)); checks non-dependent spouses' "
        "tax_unit_itemizes because the model does not represent separate "
        "itemized deductions for a dependent's own return."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/63#c_5",
        "https://www.law.cornell.edu/uscode/text/26/63#c_6_A",
        "https://www.law.cornell.edu/uscode/text/26/63#f",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=35",
    )

    def formula(person, period, parameters):
        standard = parameters(period).gov.irs.deductions.standard
        earned_income = max_(
            person("standard_deduction_worksheet_earned_income_person", period), 0
        )
        married = person.marital_unit.nb_persons() == 2
        filing_status = where(married, FilingStatus.SEPARATE, FilingStatus.SINGLE)
        regular_standard_deduction = standard.amount[filing_status]
        basic = min_(
            regular_standard_deduction,
            max_(
                standard.dependent.amount,
                standard.dependent.additional_earned_income + earned_income,
            ),
        )
        aged_or_blind_count = (
            person("age", period) >= standard.aged_or_blind.age_threshold
        ).astype(int) + person("is_blind", period).astype(int)
        additional = standard.aged_or_blind.amount[filing_status] * aged_or_blind_count
        # IRC 63(c)(6)(A): zero only when the dependent's own spouse (in the
        # dependent's marital_unit, not the claimant's tax unit) itemizes.
        spouse_itemizes = married & person.marital_unit.any(
            ~person("is_tax_unit_dependent", period)
            & person.tax_unit("tax_unit_itemizes", period)
        )
        return where(spouse_itemizes, 0, basic + additional)
