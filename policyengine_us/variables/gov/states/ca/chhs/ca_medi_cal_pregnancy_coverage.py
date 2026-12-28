from policyengine_us.model_api import *


class ca_medi_cal_pregnancy_coverage(Variable):
    value_type = bool
    entity = Person
    label = "Qualifying Medi-Cal coverage during the last completed pregnancy"
    definition_period = YEAR
    documentation = """
    Includes retroactive Medi-Cal eligibility during pregnancy under
    WIC section 14005.185(a)-(b) and CalSAWS section 2.2.2(3).
    Supply this history for each period of postpartum care. Current
    enrollment alone does not establish pregnancy coverage.
    """
    reference = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14005.185.&lawCode=WIC"
