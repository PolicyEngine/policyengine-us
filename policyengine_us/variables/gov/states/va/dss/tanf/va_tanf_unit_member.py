from policyengine_us.model_api import *


class va_tanf_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Virginia TANF assistance unit"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        # Virginia TANF Manual, Chapter 300, PDF pages 8–9 and 71.
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=8",
        # (B) and (C)
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section30/",
    )

    def formula(person, period, parameters):
        return person("ssi", period) <= 0
