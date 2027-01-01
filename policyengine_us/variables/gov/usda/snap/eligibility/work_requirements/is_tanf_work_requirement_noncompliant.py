from policyengine_us.model_api import *


class is_tanf_work_requirement_noncompliant(Variable):
    value_type = bool
    entity = Person
    label = "Does not comply with TANF work requirements"
    documentation = (
        "Whether this person does not comply with the work requirements of the "
        "Temporary Assistance for Needy Families (TANF) program. SNAP's time "
        "limit takes a parent in a family with a TANF cash grant to comply, "
        "because States cut or end the grant of a family whose parent refuses "
        "to work. Set true to say otherwise. A January entry applies to every "
        "later month of the same year until another month is entered. "
        "This doesn't change the grant."
    )
    definition_period = MONTH
    default_value = False
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/607#e",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(iii)",
    )
