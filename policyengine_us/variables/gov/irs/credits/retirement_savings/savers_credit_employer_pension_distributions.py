from policyengine_us.model_api import *


class savers_credit_employer_pension_distributions(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Employer pensions that reduce the saver's credit contributions"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/25B#d_2",
        "https://www.irs.gov/pub/irs-pdf/f8880.pdf#page=2",
    )

    def formula(person, period, parameters):
        # Only the two inputs that stand for employee pensions count. Military
        # retirement pay has an input of its own. A nontaxable amount can be a
        # rollover, which Form 8880 leaves out.
        pension = max_(person("taxable_private_pension_income", period), 0) + max_(
            person("taxable_public_pension_income", period), 0
        )
        other = max_(person("savers_credit_other_annuity_income", period), 0)
        own = max_(pension - other, 0)
        # Section 25B(d)(2)(D) includes both spouses in each joint column.
        filer = person("is_tax_unit_head_or_spouse", period)
        joint = person.tax_unit("tax_unit_is_joint", period)
        both = person.tax_unit.sum(where(filer, own, 0))
        return where(joint & filer, both, own)
