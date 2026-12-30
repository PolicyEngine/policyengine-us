from policyengine_us.model_api import *


class nc_demographic_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "North Carolina Demographic eligibility for TANF"
    documentation = "Whether any person in a family applying for the Temporary Assistance for Needy Families program meets demographic requirements."
    defined_for = StateCode.NC
    reference = (
        # 10A NCAC 71W .0404(a), "Kinship and living with a specified relative"
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20w/subchapter%20w%20rules.pdf#page=4",
        "https://www.law.cornell.edu/uscode/text/42/608#a_1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility
        person = spm_unit.members
        is_child = (person("age", period) < p.age_limit) | person(
            "nc_tanf_pupil_of_18", period
        )

        household_size = spm_unit("nc_tanf_household_size", period)
        # 10A NCAC 71W .0404(a): children "must have one of the following
        # relationships within the household" (parents and other relatives),
        # and 42 U.S.C. 608(a)(1) requires "a minor child who resides with
        # the family". A minor who is the whole unit lives with no relative.
        # The model has no kinship input, so any other member of the unit
        # stands in for the relative, which also keeps a minor parent and
        # their child.
        lone_minor = spm_unit.nb_persons() == 1

        return spm_unit.any(is_child) & ~lone_minor & (household_size > 0)
