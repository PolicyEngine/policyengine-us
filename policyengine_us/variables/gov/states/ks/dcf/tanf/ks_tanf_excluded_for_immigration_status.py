import numpy as np

from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


class ks_tanf_excluded_for_immigration_status(Variable):
    value_type = bool
    entity = Person
    label = "Parent, spouse or child excluded from Kansas TANF for immigration status"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/current/keesm4113.htm#4113",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6500.htm#6510",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6500.htm#6520",
    )

    # Federal law has defined qualified noncitizens since August 22, 1996
    # (8 U.S.C. 1641), so 1997 is the first full year with an exclusion.
    def formula_1997(person, period, parameters):
        lacks_status = ~person("is_citizen_or_legal_immigrant", period)
        if not lacks_status.any():
            return lacks_status

        # Apply the same child definition before the federal series starts.
        age_date = max(str(period.start), "2010-07-01")
        p = parameters(age_date).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", period)
        child = person("age", period) < where(student, p.student, p.non_student)
        parent = is_parent_of_child_in_spm_unit(person, period, child)
        filer = person("is_tax_unit_head_or_spouse", period)
        if period.start.year < FIRST_MODELED_YEAR:
            # Federal filing status needs tax rules that start in 2015.
            joint = person.tax_unit("tax_unit_married", period)
        else:
            status = person.tax_unit("filing_status", period)
            joint = status == status.possible_values.JOINT

        # Without a parent ID, use the child's return even when the reported
        # child count defaults to zero. A named parent can live elsewhere.
        unlinked_child = child & ~has_parent_ids(person, period)
        responsible = filer & (parent | person("is_pregnant", period))
        units = person.spm_unit.reference_entity.members_entity_id
        rows = np.arange(person.count)
        excluded = child | parent
        for other in group_member_indices(person.tax_unit):
            same_unit = (other >= 0) & (other != rows) & (units[other] == units)
            excluded = excluded | (
                filer
                & same_unit
                & (unlinked_child[other] | (joint & responsible[other]))
            )
        return excluded & lacks_status
