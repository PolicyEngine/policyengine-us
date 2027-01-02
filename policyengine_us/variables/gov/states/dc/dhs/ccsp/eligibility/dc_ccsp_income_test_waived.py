from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    caregiver_matches,
    children_in_care,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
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
        return spm_unit.any(
            spm_unit.members("dc_ccsp_child_income_test_waived", period)
        )


class dc_ccsp_child_income_test_waived(Variable):
    value_type = bool
    entity = Person
    label = "Income test waived for DC child care subsidies"
    definition_period = MONTH
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.ccsp.age_threshold
        spm_unit = person.spm_unit
        age = person("age_in_month", period)
        is_disabled = person("is_disabled", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        caregiver = person("dc_ccsp_caregiver", period)
        has_disabled_parent = spm_unit.any((filer | caregiver) & is_disabled)
        is_homeless = person.household("is_homeless", period)
        # Manual 2.4.2.5 says "age 19 or younger", which lasts until the 20th
        # birthday, so compare completed years of age.
        is_teen_parent = np.floor(age) <= p.teen_parent
        eligible_child = person("dc_ccsp_eligible_child", period)
        teen_parent = caregiver & is_teen_parent
        # A teen filer may be an unnamed second parent. Keep the waiver
        # only if a child in care has an open parent slot and fits the age gap.
        uncertain = filer & ~caregiver & is_teen_parent
        if uncertain.any():
            # Only an explicit no rules out a filer. Core also fills blanks with false.
            entries = entered_values(person, "dc_ccsp_caregiver", period)
            if entries is not None:
                uncertain &= np.array([value is None for value in entries])
        possible = np.zeros(person.count, dtype=bool)
        if uncertain.any():
            year = period.this_year
            first, second = co_resident_parent_indices(person, period)
            open_child = children_in_care(person, period) & ((first < 0) | (second < 0))
            one, two = person("parent_1_id", year), person("parent_2_id", year)
            both_named = (one != 0) & (two != 0) & (one != two)
            # Two distinct IDs exclude a different identified filer. Only the
            # filer's own missing ID leaves an absent parent's identity open.
            unknown = person("person_id", year) == 0
            years = person("age", year)
            oldest = spm_unit.max(where(uncertain, years, -np.inf))
            unidentified = spm_unit.max(where(uncertain & unknown, years, -np.inf))
            possible = open_child & (
                where(both_named, unidentified, oldest) - years >= PARENT_AGE_GAP
            )
        settled, waived = caregiver_matches(
            person, period, is_disabled | is_teen_parent
        )
        family_waiver = has_disabled_parent | spm_unit.any(teen_parent | possible)
        # Manual 2.4.2.1: a qualifying child's court or CFSA protective
        # supervision waives income, activity, and copayment requirements.
        court_supervision = person("is_under_court_supervision", period.this_year)
        protective = person("receives_or_needs_protective_services", period.this_year)
        foster = person("is_in_foster_care", period)
        has_protective_child = spm_unit.any(
            eligible_child & (court_supervision | protective | foster)
        )
        return (
            is_homeless
            | has_protective_child
            | where(settled, waived | possible, family_waiver)
        )
