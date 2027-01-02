from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._newest_entry import newest_entry
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


def outside_family(spm_unit, period, parameters):
    """Adults whom OAC 5180:6-1-02(A)(2)(a) leaves out: they are nobody's caretaker.

    Caretakers are the parents whom the children here
    name, their spouses and anybody entered as a former Ohio Works First
    caretaker. A filer's grown children, a caretaker's parents and the spouses
    of both stay out. If anybody's place stays open, everybody counts.
    """
    person = spm_unit.members
    year = period.this_year
    p = parameters(period).gov.states.oh.dcy.ccap
    age = person("age", year)
    minor = age < p.income.countable_income.minor_age_limit
    child = minor | person("oh_ccap_eligible_child", period)
    # OAC 5180:6-1-02(B)(3). Another family's later entry can mask
    # either the child's continuation or the family's enrollment.
    continuing = ~minor & newest_entry(person, "oh_ccap_child_age_continuation", period)
    if np.any(continuing):
        enrolled = newest_entry(spm_unit, "oh_ccap_enrolled", period)
        limit = p.eligibility.special_needs_child_age_limit
        child |= (
            continuing
            & spm_unit.project(enrolled)
            & person("oh_ccap_special_needs", period)
            & (age < limit + p.eligibility.continuing_child_age_extension)
            & person("is_ccdf_immigration_eligible_child", year)
        )
    filer = person("is_tax_unit_head_or_spouse", year)
    units = spm_unit.members_entity_id
    links = [
        (index, (index >= 0) & (units[index] == units))
        for index in co_resident_parent_indices(person, year)
    ]
    flags = np.zeros((4, person.count), dtype=bool)
    parent_here, names_filer, parent, grandparent = flags
    for index, here in links:
        parent_here |= here
        names_filer |= here & filer[index]
        parent[index[child & here]] = True
    for index, here in links:
        grandparent[index[parent & here]] = True

    # A linked parent's count identifies an unlinked grown child only
    # when every other resident is that parent's child.
    all_others = (
        parent
        & filer
        & (
            person("own_children_in_household", year)
            == person.household.nb_persons() - 1
        )
    )
    names_filer |= (
        ~child
        & ~parent
        & ~has_parent_ids(person, year)
        & person.spm_unit.any(all_others)
    )

    def with_spouse(people):
        couple = person.marital_unit.nb_persons() == 2
        return (
            people
            | (filer & person.tax_unit.any(people & filer))
            | (couple & person.marital_unit.any(people))
        )

    caretaker = with_spouse(parent | person("oh_ccap_owf_transitional", period))
    # Somebody who claims a child or a caretaker may be needed for the care.
    claims = filer & person.tax_unit.any(child | caretaker)
    outside = with_spouse(names_filer | grandparent) & ~(child | caretaker | claims)
    is_open = where(child, ~parent_here, ~outside & (grandparent | ~caretaker))
    return outside & ~spm_unit.project(spm_unit.any(is_open))


class oh_ccap_fpg(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Ohio CCAP monthly federal poverty guideline"
    defined_for = StateCode.OH
    reference = (
        "https://dam.assets.ohio.gov/image/upload/childrenandyouth.ohio.gov/For%20Partners/Rules%20and%20Resources/2025/PL_21.pdf#page=1",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5180:6-1-02",
    )

    def formula(spm_unit, period, parameters):
        # DCY publishes the income standards each October first from that
        # year's federal poverty guidelines — 5180:6-1-02(F)(1)(b) requires
        # annual publication in a child care manual procedure letter — and
        # they remain in effect until the next annual letter, so months
        # before October use the prior year's guideline (same October-vintage
        # pattern as snap_fpg).
        n = spm_unit("spm_unit_size", period.this_year)
        n = n - spm_unit.sum(outside_family(spm_unit, period, parameters))
        state_group = spm_unit.household("state_group_str", period.this_year)
        year = period.start.year
        month = period.start.month
        if month >= 10:
            instant_str = f"{year}-10-01"
        else:
            instant_str = f"{year - 1}-10-01"
        p_fpg = parameters(instant_str).gov.hhs.fpg
        p1 = p_fpg.first_person[state_group] / MONTHS_IN_YEAR
        pn = p_fpg.additional_person[state_group] / MONTHS_IN_YEAR
        return p1 + pn * (n - 1)


def monthly_fpg_ceiling(fpg, rate):
    # Core stores monthly guidelines as float32. An exact dollar endpoint
    # can land just above that dollar after division by twelve. Treat it as
    # exact only if the implied guideline has the same stored value. This
    # preserves even sub-cent increases that the input can represent.
    product = fpg.astype(np.float64) * rate
    lower = np.floor(product)
    implied_fpg = (lower / where(rate > 0, rate, 1)).astype(fpg.dtype)
    return where(fpg == implied_fpg, lower, np.ceil(product))
