from policyengine_us.model_api import *


class va_tanf_minor_parent_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from Virginia TANF minor-parent residence requirements"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Set for an emancipated minor parent or a parent meeting a statutory "
        "exception to supervised residence. Use the placement input for an "
        "approved supervised home."
    )
    reference = (
        "https://law.lis.virginia.gov/vacode/title63.2/chapter6/section63.2-607/"
    )
