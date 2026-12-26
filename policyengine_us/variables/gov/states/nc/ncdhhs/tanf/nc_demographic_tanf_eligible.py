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
        return (
            spm_unit("nc_tanf_monthly_demographic_eligible", period, options=[ADD]) > 0
        )
