from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.twc.ccs.eligibility.tx_ccs_eligible_child import (
    ccs_child_age_eligible,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_school_attendance import (
    TXCCSSchoolAttendance,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def ccs_parent_indices(person, year):
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    return (
        where(unit[first] == unit, first, -1),
        where(unit[second] == unit, second, -1),
    )


class tx_ccs_teen_parent_applicant(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Texas CCS teen parent applying for their own child"
    defined_for = StateCode.TX
    documentation = (
        "Identify one verified teen parent applying for their own child. "
        "If omitted, infer the applicant only when all other children of eligible age "
        "in the SPM unit link to the same single teen parent. Supply parent IDs "
        "to identify children in the teen's family and report separate applications "
        "in separate SPM units."
    )
    # 40 TAC §§809.2(27), 809.50(e), PDF pages 9 and 33
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=9"

    def formula_2013_01_08(person, period, parameters):
        year = period.this_year
        age = np.floor(person("age", year))
        school = person("tx_ccs_school_attendance", period)
        p = parameters(period).gov.states.tx.twc.ccs.income.teen_parent
        teen = (age <= p.maximum_age_without_secondary_school) | (
            (age <= p.maximum_age) & (school == TXCCSSchoolAttendance.SECONDARY)
        )
        first, second = ccs_parent_indices(person, year)
        care_age = ccs_child_age_eligible(person, period, parameters)
        parents = np.concatenate((first[care_age], second[care_age]))
        has_care_age_child = (
            np.bincount(parents[parents >= 0], minlength=person.count) > 0
        )
        candidate = teen & has_care_age_child
        child_of_teen = ((first >= 0) & candidate[first]) | (
            (second >= 0) & candidate[second]
        )
        return (
            candidate
            & (person.spm_unit.sum(candidate) == 1)
            & ~person.spm_unit.any(care_age & ~candidate & ~child_of_teen)
        )
