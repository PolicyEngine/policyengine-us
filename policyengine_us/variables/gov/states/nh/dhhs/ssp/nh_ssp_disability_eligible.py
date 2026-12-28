from policyengine_us.model_api import *


class nh_ssp_disability_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets New Hampshire APTD disability criteria"
    definition_period = YEAR
    defined_for = StateCode.NH
    reference = (
        "https://gc.nh.gov/rsa/html/XII/167/167-6.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-0920.htm",
        "https://www.ecfr.gov/current/title-20/section-416.261",
        "https://www.ecfr.gov/current/title-20/section-416.262",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
    )
    documentation = """
    State disability eligibility requires the federal disability criteria,
    including the substantial gainful activity test for initial applicants,
    and the state's 48-month impairment-duration test. The formula uses the
    permanent and total disability flag for the duration test. Set
    nh_ssp_disability_eligible directly for qualifying impairments of finite
    duration.

    For a qualifying section 1619(a) recipient, set
    ssi_section_1619a_continuing_recipient so federal SSI and state
    disability use the same prior eligibility determination. Overriding
    state disability alone can leave federal SSI at zero above SGA.
    If special cash SSI is payable but missing, supply the monthly ssi
    amount as well. Otherwise He-W 654.04(c) income is understated and
    the state grant can be too high.
    """
    # NOTE: is_permanently_and_totally_disabled is an input that defaults to
    # false, so microsimulation pays Aid to the Permanently and Totally Disabled
    # only where the dataset sets it; Old Age Assistance and Aid to the Needy
    # Blind do not depend on it.

    def formula(person, period, parameters):
        return person("is_ssi_disabled", period) & person(
            "is_permanently_and_totally_disabled", period
        )
