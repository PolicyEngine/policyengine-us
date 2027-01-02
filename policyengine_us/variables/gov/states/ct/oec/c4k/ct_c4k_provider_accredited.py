from policyengine_us.model_api import *


class ct_c4k_provider_accredited(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Whether the child's Care 4 Kids provider is accredited"
    documentation = (
        "For a center: national accreditation by NAEYC, NEASC or COA. From "
        "February 1, 2026, a center with NAEYC counts only with its highest "
        "level, Accreditation+. For a licensed family home: accreditation by "
        "NAFCC. If nothing is entered, the model assumes no accreditation, and "
        "the family of an accredited provider then gets too little."
    )
    reference = (
        "https://www.ctoec.org/forms-documents/2024-mrs.pdf#page=10",
        "https://www.ctoec.org/forms-documents/naeyc-accreditation-and-transmittal-12-2025.pdf#page=1",
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.cga.ct.gov/2020/rpt/pdf/2020-R-0274.pdf#page=1",
    )
