from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    arp_applicants,
    custodial_applicants,
    dependent_children,
    qualified_applicants,
    other_parent_or_spouse,
    selected_coparents,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
)


class wi_works_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wisconsin Works eligible"
    definition_period = MONTH
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/141/1/b",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/145",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/148",
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/02/2.02.1_List_of_Criteria.htm",
        "https://docs.legis.wisconsin.gov/code/admin_code/dcf/101_199/101/09",
    )
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        income = spm_unit("wi_works_income_eligible", period)
        resources = spm_unit("wi_works_resources_eligible", period)
        qualified = qualified_applicants(person, period)
        custodial = custodial_applicants(person, period, parameters)
        p = parameters(period).gov.states.wi.dcf.works.placement
        # Section 49.145(2)(q) precludes a second employment placement.
        # An existing position in this unit already uses its single grant.
        children = dependent_children(person, period, parameters)
        elsewhere = other_parent_or_spouse(
            person,
            period.this_year,
            children,
            person("wi_works_in_employment_position", period),
            outside_unit=True,
        )
        qualified = qualified & ~elsewhere
        has_applicant = spm_unit.any(
            selected_coparents(person, period, children, custodial & qualified)
            | arp_applicants(person, period, p, custodial, qualified)
        )

        # An explicitly supplied demographic flag can stand in for missing
        # family details in a one-person unit.
        if has_input_for_period(
            spm_unit.simulation, "is_demographic_tanf_eligible", period
        ):
            demographic = spm_unit("is_demographic_tanf_eligible", period)
            missing_family_details = (spm_unit.nb_persons() == 1) & ~spm_unit.any(
                children
                | person("is_pregnant", period)
                | household_has_parent_ids(person, period.this_year)
            )
            has_applicant = demographic & (
                has_applicant | (missing_family_details & spm_unit.any(qualified))
            )

        return income & resources & has_applicant
