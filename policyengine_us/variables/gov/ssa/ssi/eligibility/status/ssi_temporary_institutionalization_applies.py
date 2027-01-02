from policyengine_us.model_api import *


class ssi_temporary_institutionalization_applies(Variable):
    value_type = bool
    entity = Person
    label = "Federal SSI temporary institutionalization exception applies"
    definition_period = MONTH
    calculate_output = calculate_output_add
    documentation = """
    Set for a month in which SSI continues at the community rate under the
    temporary institutionalization exception. The $30 facility rate does not
    apply in that month, whether Medicaid, private insurance or both pay for
    the care. A stay alone does not establish continuation. Report each
    protected month. An annual answer covers all twelve months and unreported
    months are false. Supply any actual federal cash payment separately
    through ssi.
    """
    reference = (
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-B/section-416.212#p-416.212(b)(1)",
        "https://secure.ssa.gov/poms.nsf/lnx/0500520140",
    )
