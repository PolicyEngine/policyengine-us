from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    applicant_status,
    arp_applicants,
    custodial_applicants,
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
        demographic = spm_unit("is_demographic_tanf_eligible", period)
        income = spm_unit("wi_works_income_eligible", period)
        resources = spm_unit("wi_works_resources_eligible", period)

        citizenship, on_ssi, qualified = applicant_status(person, period)
        custodial = custodial_applicants(person, period, parameters)
        has_qualified_parent = spm_unit.any(custodial & qualified)

        p = parameters(period).gov.states.wi.dcf.works.placement
        _, qualified_arp = arp_applicants(person, period, p, qualified)
        reported_custodial = person("wi_works_custodial_parent", period)
        all_reported_custodial_on_ssi = spm_unit.any(
            reported_custodial & on_ssi
        ) & ~spm_unit.any(reported_custodial & ~on_ssi)
        # Apply the ARP applicant requirements from January 2010.
        has_qualified_pregnancy = where(
            p.arp_requires_qualified_unmarried_applicant,
            spm_unit.any(qualified_arp),
            spm_unit.any(person("is_pregnant", period))
            & spm_unit.any(citizenship)
            & ~all_reported_custodial_on_ssi,
        )

        # Support a unit-level demographic input supplied without family details.
        demographic_override = (spm_unit.nb_persons() == 1) & ~spm_unit.any(
            person("is_person_demographic_tanf_eligible", period)
            | household_has_parent_ids(person, period.this_year)
        )
        has_applicant = (
            has_qualified_parent
            | has_qualified_pregnancy
            | (demographic_override & spm_unit.any(qualified))
        )
        return demographic & income & resources & has_applicant
