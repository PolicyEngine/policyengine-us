from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def own_pension(person, period):
    # Only the two inputs that stand for employee pensions count. Military
    # retirement pay has an input of its own. A nontaxable amount can be a
    # rollover, which Form 8880 leaves out.
    pension = max_(person("taxable_private_pension_income", period), 0) + max_(
        person("taxable_public_pension_income", period), 0
    )
    other = max_(person("savers_credit_other_annuity_income", period), 0)
    return max_(pension - other, 0)


def pension_for_filer(person, period, paired):
    """Employer pension of an earlier year, with the spouse's share."""
    own = own_pension(person, period)
    unit = person.tax_unit.reference_entity
    # An inferred joint return can include an unrelated adult. Only explicit
    # filing information overrides separate marital units.
    spouse = reported(person, "is_tax_unit_spouse", period) & person(
        "is_tax_unit_spouse", period
    )
    explicit = (
        unit("tax_unit_roles_supplied", period)
        | unit.any(spouse)
        | (reported(unit, "filing_status", period) & unit("tax_unit_is_joint", period))
    )
    amounts = where(paired, own, 0)
    marriage = person.marital_unit
    ids = unit.members_entity_id
    same_return = marriage.min(ids) == marriage.max(ids)
    shared = where(
        unit.project(explicit),
        person.tax_unit.sum(amounts),
        where(same_return, marriage.sum(amounts), own),
    )
    return where(paired, shared, own)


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
        own = own_pension(person, period)
        # Section 25B(d)(2)(D) includes both spouses in each joint column.
        filer = person("is_tax_unit_head_or_spouse", period)
        joint = person.tax_unit("tax_unit_is_joint", period)
        both = person.tax_unit.sum(where(filer, own, 0))
        return where(joint & filer, both, own)
