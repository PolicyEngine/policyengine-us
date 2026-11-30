from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class mn_mfip_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Minnesota MFIP"
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.02#stat.142G.02.12",
        "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1",
        "https://www.revisor.mn.gov/statutes/cite/142G.13",
        "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.2",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.mfip.eligibility
        person = spm_unit.members
        year = period.this_year
        demographic = spm_unit("is_demographic_tanf_eligible", period)
        pregnant = spm_unit.any(person("is_pregnant", year))

        # A linked co-resident parent can meet the child's caregiver requirement.
        # Use another adult or parent in the unit as a proxy for a caregiver.
        parent_1, parent_2 = co_resident_parent_indices(person, year)
        potential_caregiver = person("is_adult", year) | person("is_parent", year)
        other_caregiver_in_unit = (
            person.spm_unit.sum(potential_caregiver) > potential_caregiver
        )
        has_caregiver = (parent_1 >= 0) | (parent_2 >= 0) | other_caregiver_in_unit
        child_with_caregiver = spm_unit.any(
            person("is_person_demographic_tanf_eligible", period) & has_caregiver
        )
        caregiver_eligible = where(
            p.requires_caregiver, pregnant | child_with_caregiver, True
        )

        status = person("immigration_status", year).decode_to_str()
        state_funded = np.isin(status, p.state_funded_immigration_statuses)
        federal_status = person("is_citizen_or_legal_immigrant", year)
        immigration = spm_unit.any(federal_status | state_funded)

        income = spm_unit("mn_mfip_income_eligible", period)
        resources = spm_unit("mn_mfip_resources_eligible", period)
        combined_payment = spm_unit("mn_mfip_combined_payment", period)
        meets_minimum = combined_payment >= p.minimum_combined_payment
        return (
            demographic
            & caregiver_eligible
            & income
            & resources
            & immigration
            & meets_minimum
        )
