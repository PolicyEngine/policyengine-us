from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class dc_ccsp_income_test_waived(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income test exemption under DC Child Care Subsidy Program (CCSP)"
    definition_period = MONTH
    reference = (
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=10",
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=11",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.dc.dhs.ccsp.age_threshold
        person = spm_unit.members
        age = person("age_in_month", period)
        is_disabled = person("is_disabled", period)
        # parent is disabled # income waived
        filer = person("is_tax_unit_head_or_spouse", period)
        caregiver = person("dc_ccsp_caregiver", period)
        has_disabled_parent = spm_unit.any((filer | caregiver) & is_disabled)
        # child is homeless # income waived
        is_homeless = spm_unit.household("is_homeless", period)
        # parent is teen parent (age <= 19) # income waived
        # Manual 2.4.2.5 says "age 19 or younger", which lasts until the 20th
        # birthday, so compare completed years of age.
        is_teen_parent = np.floor(age) <= p.teen_parent
        eligible_child = person("dc_ccsp_eligible_child", period)
        teen_parent = caregiver & is_teen_parent
        # A teen filer may be an unnamed second parent. Keep the waiver
        # only if a child in care has an open parent slot and fits the age gap.
        uncertain = filer & ~caregiver & is_teen_parent
        if uncertain.any():
            days = person("childcare_attending_days_per_month", period.this_year)
            attending = eligible_child & (days > 0)
            child = where(person.spm_unit.any(attending), attending, eligible_child)
            first, second = co_resident_parent_indices(person, period)
            open_child = child & ((first < 0) | (second < 0))
            # Two IDs name both parents, also a parent who lives elsewhere. If
            # somebody at home has no person_id, an ID may name that person. This
            # also keeps the waiver if only a child has no person_id, although
            # the filer's own person_id then shows that no ID names the filer.
            year = period.this_year
            ids = person("parent_1_id", year), person("parent_2_id", year)
            both_named = (ids[0] != 0) & (ids[1] != 0) & (ids[0] != ids[1])
            all_have_ids = ~person.household.any(person("person_id", year) == 0)
            open_child &= ~(both_named & all_have_ids)
            years = person("age", year)
            youngest = person.spm_unit.min(where(open_child, years, np.inf))
            teen_parent |= uncertain & (years - youngest >= PARENT_AGE_GAP)
        has_teen_parent = spm_unit.any(teen_parent)
        # Manual 2.4.2.1: a qualifying child's court or CFSA protective
        # supervision waives income, activity, and copayment requirements.
        court_supervision = person("is_under_court_supervision", period.this_year)
        protective = person("receives_or_needs_protective_services", period.this_year)
        foster = person("is_in_foster_care", period)
        has_protective_child = spm_unit.any(
            eligible_child & (court_supervision | protective | foster)
        )
        return (
            has_disabled_parent | is_homeless | has_teen_parent | has_protective_child
        )
