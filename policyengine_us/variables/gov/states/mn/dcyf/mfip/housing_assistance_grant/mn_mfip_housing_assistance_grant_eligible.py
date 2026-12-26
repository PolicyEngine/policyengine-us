from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import mfip_grant


class mn_mfip_housing_assistance_grant_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Minnesota MFIP housing assistance grant"
    documentation = (
        "A family on MFIP gets the housing assistance grant unless only children "
        "are in the grant, or it has a federal rent subsidy without an exemption. "
        "The exemption for a caregiver who is needed at home to care for somebody "
        "has no input. An entered tanf amount counts as holding the grant "
        "already, so nobody is eligible for more."
    )
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.32#stat.142G.32.1",
        "https://www.revisor.mn.gov/statutes/cite/142G.01#stat.142G.01.8",
        "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1",
        "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.3",
        "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-072967.pdf#page=6",
    )
    defined_for = "mn_mfip_eligible"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        if has_input_for_period(spm_unit.simulation, "tanf", year):
            return False
        person = spm_unit.members
        p = parameters(period).gov.states.mn.dcyf.mfip
        # 142G.16, subd. 2: the whole grant must be at least $1.
        grant = mfip_grant(spm_unit, period, parameters).astype(np.float64)
        on_mfip = np.round(grant, 3) >= p.minimum_grant

        # 142G.32, subd. 1(a)(2) and 142G.01, subd. 8: a unit without a caregiver
        # is a child-only case. SSI and Minnesota Supplemental Aid recipients
        # and undocumented members aren't in the unit.
        gets_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        status = person("immigration_status", year)
        in_unit = ~(
            gets_ssi
            | (person("mn_msa_person", period) > 0)
            | (status == status.possible_values.UNDOCUMENTED)
        )
        age = person("age", year)
        p_age = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        is_student = person("is_in_secondary_school", period)
        caregiver = (
            (age >= where(is_student, p_age.student, p_age.non_student))
            | person("is_parent", year)
            | person("is_pregnant", period)
        )
        has_caregiver = spm_unit.any(caregiver & in_unit)

        # 142G.32, subd. 1(a)(1): a federal rent subsidy bars the grant only if
        # the $50 subsidy rule of 142G.31, subd. 6 applies to the family.
        subsidized = spm_unit("mn_mfip_has_rent_subsidy", year)
        incapacitated = person("is_disabled", year) | person(
            "is_incapable_of_self_care", year
        )
        elderly = age >= p.housing_assistance_grant.subsidy_exempt_age
        exempt = spm_unit.any(
            (in_unit & elderly)
            | (in_unit & caregiver & incapacitated)
            | (caregiver & gets_ssi)
        )
        return on_mfip & has_caregiver & (~subsidized | exempt)
