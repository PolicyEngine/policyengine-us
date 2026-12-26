from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class tx_tanf_gross_child_support(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF child support before the deduction"
    documentation = (
        "The child support entered on each person that counts. Support that a tax "
        "filer collects is the income of the filer's children, so it counts even if "
        "the filer receives SSI. It is split equally among the children whom parent "
        "ids show to be the filer's, or else the children on the filer's return, and "
        "the part of a child who receives SSI does not count. Support entered on "
        "anyone else is that person's own income. So is the support of a filer "
        "without such children."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        # A-1326.2: ongoing support "is considered as income to the children, even if
        # someone else living in the home receives it", and one payment for several
        # children is "prorated among all of the children".
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1320-types-income",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-404",
    )
    defined_for = StateCode.TX

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(person, period, parameters):
        year = period.this_year
        yearly = person("child_support_received", year).astype(np.float64)
        without_ssi = ~(person("receives_ssi", period) | (person("ssi", period) > 0))
        child = person("tx_tanf_age_eligible_child", period)

        # § 372.403(3) also counts the income of a disqualified brother or sister, so
        # only SSI takes a child's part out.
        named = linked_child_count(person, year, child)
        children = where(named > 0, named, person.tax_unit.sum(child))
        counted_children = where(
            named > 0,
            linked_child_count(person, year, child & without_ssi),
            person.tax_unit.sum(child & without_ssi),
        )
        collects = person("is_tax_unit_head_or_spouse", period) & (children > 0)
        # Multiply first, so that an exact share of the yearly amount stays exact.
        counted = np.round(yearly, 2) * where(collects, counted_children, without_ssi)
        return counted / (where(collects, children, 1) * MONTHS_IN_YEAR)
