from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.assistance_unit.tx_tanf_immigration_disqualified_parent import (
    has_unknown_parent,
    lives_with_named_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class tx_tanf_gross_child_support(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF child support before the deduction"
    documentation = (
        "The child support entered on each person that counts. Support that a tax "
        "filer or a person on SSI collects is the income of that person's children, "
        "so it counts even if the person receives SSI. It is split equally among the "
        "children whom parent ids show to be the person's, or else the children on "
        "the filer's return, and the part of a child who receives SSI does not count. "
        "A child on the return whose ids name no parent in the home shares in the "
        "split too. If an adult on SSI has no such children, all of the support "
        "counts while a child is in the certified group. Support entered on anyone "
        "else is that person's own income."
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
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        files = person("is_tax_unit_head_or_spouse", period)
        child = person("tx_tanf_age_eligible_child", period) & ~files

        # § 372.403(3) also counts the income of a disqualified brother or sister, so
        # only SSI takes a child's part out. Someone else's return does not show whose
        # child is whose, so it takes no part out.
        named = linked_child_count(person, year, child)
        unplaced = (
            child
            & has_unknown_parent(person, period)
            & ~lives_with_named_parent(person, year)
        )
        children = where(
            named > 0,
            named + person.tax_unit.sum(unplaced),
            files * person.tax_unit.sum(child),
        )
        left_out = where(
            named > 0,
            linked_child_count(person, year, child & on_ssi)
            + files * person.tax_unit.sum(unplaced & on_ssi),
            files * person.tax_unit.sum(child & on_ssi),
        )
        collects = (files | on_ssi) & (children > 0)
        has_child_in_group = person.spm_unit.any(
            person("tx_tanf_eligible_child", period)
        )
        counts_in_full = ~on_ssi | (~child & has_child_in_group)
        # Multiply first, so that an exact share of the yearly amount stays exact.
        counted = np.round(yearly, 2) * where(
            collects, children - left_out, counts_in_full
        )
        return counted / (where(collects, children, 1) * MONTHS_IN_YEAR)
